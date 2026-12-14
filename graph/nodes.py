from typing import Any, Dict
from langgraph.types import interrupt
from schema.input_schema import HiringRequest
from agents.input_requirement_checker import check_requirements
from agents.search_planner import create_search_plan
from agents.market_analyzer import analyze_market_data
from services.job_collector import collect_jobs
from services.data_processor import process_job_data,deduplicate_jobs
from services.report_generator import generate_market_report_pdf


def get_request_from_state(state: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "role": state.get("role", ""),
        "location": state.get("location", ""),
        "experience": state.get("experience"),
        "work_mode": state.get("work_mode", "Any"),
        "employment_type": state.get("employment_type", "Any"),
        "currency": state.get("currency", "INR"),
        "date_range": state.get("date_range", "Last 30 days"),
        "target_postings": state.get("target_postings", 100)
    }


def validate_request_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate user input using Pydantic and the LLM.

    If clarification is required, pause and request
    a corrected hiring request from the recruiter.
    """
    request_data = get_request_from_state(state)
    validation_errors = []

    try:
        request = HiringRequest.model_validate(request_data)
    except Exception as error:
        validation_errors.append(str(error))
        corrected_data = interrupt({
            "type": "input_correction",
            "message": (
                "Some hiring requirements are invalid. "
                "Please correct the following fields and "
                "submit the complete hiring request."
            ),
            "errors": validation_errors,
            "current_request": request_data
        })

        request = HiringRequest.model_validate(corrected_data)
        request_data = request.model_dump()

    # Semantic validation using the LLM.
    requirement_result = check_requirements(request)

    if requirement_result.decision == "CLARIFY":
        clarification_answers = interrupt({
            "type": "requirement_clarification",
            "message": (
                "Please clarify the hiring requirements "
                "before the search begins."
            ),
            "questions": (
                requirement_result.clarification_questions
            ),
            "reason": requirement_result.reason,
            "current_request": request.model_dump()
        })

        if not isinstance(clarification_answers, dict):
            raise ValueError(
                "Please submit the complete corrected "
                "hiring request as a dictionary."
            )

        # Validate the corrected request.
        request = HiringRequest.model_validate(clarification_answers)

        # Check the corrected request once more.
        requirement_result = check_requirements(request)

        if requirement_result.decision == "CLARIFY":
            raise ValueError("The hiring requirements are still ambiguous. ""Please provide a more specific role and location.")

    return {
        "role": request.role,
        "location": request.location,
        "experience": request.experience,
        "work_mode": request.work_mode,
        "employment_type": request.employment_type,
        "currency": request.currency,
        "date_range": request.date_range,
        "target_postings": request.target_postings,
        "is_valid": True,
        "validation_errors": [],
        "needs_clarification": False,
        "current_step": "requirements_validated"
    }

#  Create search plan
def create_search_plan_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate alternative job titles and search queries.
    """
    request = HiringRequest.model_validate(get_request_from_state(state))
    search_plan = create_search_plan(request)

    return {
        "search_plan": search_plan,
        "search_plan_approved": False,
        "search_plan_feedback": None,
        "current_step": "search_plan_created"
    }

# 3. Human approval of search plan
def approve_search_plan_node(
    state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pause execution until the recruiter approves
    or edits the search plan.
    """
    search_plan = state.get("search_plan", {})

    recruiter_response = interrupt({
        "type": "search_plan_approval",
        "message": (
            "Review the proposed job search plan. "
            "Approve it or provide an edited search plan."
        ),
        "search_plan": search_plan
    })

    if not isinstance(recruiter_response, dict):
        raise ValueError("The approval response must be a dictionary.")

    approved = recruiter_response.get("approved", False)
    updated_plan = recruiter_response.get("search_plan", search_plan)
    feedback = recruiter_response.get("feedback")

    if approved and not isinstance(updated_plan, dict):
        raise ValueError("The edited search plan must be a dictionary.")

    if approved:
        required_fields = ["primary_role","title_variants","location","search_queries"]
        missing_fields = [field for field in required_fields if field not in updated_plan]

        if missing_fields:
            raise ValueError(f"Search plan is missing: {missing_fields}")

    return {
        "search_plan": updated_plan,
        "search_plan_approved": bool(approved),
        "search_plan_feedback": feedback,
        "current_step": (
            "search_plan_approved"
            if approved
            else "search_plan_rejected"
        )
    }


def collect_jobs_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Collect one page of real job postings per title variant.

    LangGraph controls whether another collection pass
    is required.
    """
    search_plan = state.get("search_plan", {})

    if not search_plan:
        raise ValueError("Search plan is missing. Cannot collect jobs.")

    current_attempt = state.get("search_attempts", 0)

    # One collection pass.
    # Attempts 0, 1 and 2 correspond to API pages 1, 2 and 3.
    new_results = collect_jobs(
        search_plan=search_plan,
        page=current_attempt + 1,
        results_per_page=50
    )

    existing_jobs = state.get("job_postings", [])
    new_jobs = new_results.get("job_postings", [])

    # Combine previous and new results.
    combined_jobs = existing_jobs + new_jobs

    # Remove duplicates across all collection attempts.
    unique_jobs = deduplicate_jobs(combined_jobs)
    total_retrieved = (state.get("total_retrieved", 0)+ new_results.get("total_retrieved", 0))
    unique_count = len(unique_jobs)
    duplicates_removed = (total_retrieved - unique_count)
    target = state.get("target_postings", 100)
    search_attempts = current_attempt + 1
    enough_postings = (unique_count >= target)

    if enough_postings:
        collection_status = "target_reached"
    elif search_attempts >= 3:
        collection_status = "maximum_attempts_reached"
    else:
        collection_status = "more_results_required"

    return {
        "job_postings": unique_jobs,
        "total_retrieved": total_retrieved,
        "unique_postings": unique_count,
        "duplicates_removed": duplicates_removed,
        "search_attempts": search_attempts,
        "enough_postings": enough_postings,
        "collection_status": collection_status,
        "current_step": "job_collection_completed"
    }

# Process collected job data
def process_data_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Clean and analyse collected job postings.
    """
    jobs = state.get("job_postings", [])

    if not jobs:
        raise ValueError("No job postings were collected.")

    processed_data = process_job_data(
        jobs=jobs,
        date_range=state.get("date_range", "Last 30 days"),
        salary_currency=None # Do not assume source currency or salary period.
    )

    return {
        "market_analysis": processed_data,
        "current_step": "data_processing_completed"
    }


# Analyse talent market
def market_analysis_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate the structured market report.
    """
    processed_data = state.get("market_analysis")

    if not processed_data:
        raise ValueError("Processed market data is missing.")

    request = get_request_from_state(state)

    run_metadata = {
        "clarification_questions": state.get("clarification_questions", []),
        "clarification_answers": state.get("clarification_answers", []),
        "duplicates_removed": state.get("duplicates_removed", 0),
        "search_attempts": state.get("search_attempts", 1),
        "assumptions": state.get("assumptions", []),
        "limitations": state.get("limitations", [])
    }

    report = analyze_market_data(
        processed_data=processed_data,
        request=request,
        run_metadata=run_metadata
    )

    return {
        "final_report": report.model_dump(),
        "current_step": "market_analysis_completed"
    }


# Generate final PDF
def generate_pdf_node(state: Dict[str, Any]) -> Dict[str, Any]:
    report = state.get("final_report")

    if not report:
        raise ValueError("Final market report is not available.")

    pdf_path = generate_market_report_pdf(report=report)

    return {
        "pdf_path": pdf_path,
        "current_step": "pdf_generation_completed"
    }
