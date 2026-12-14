from typing import Any, Dict

def route_after_validation(state: Dict[str, Any]) -> str:
    """
    Decide whether to proceed to search planning
    or repeat requirement validation.
    """
    if state.get("is_valid", False):
        return "create_search_plan"

    return "validate_request"


# Route after search plan approval
def route_after_approval(state: Dict[str, Any]) -> str:
    """
    Proceed to collection only when the recruiter
    approves the search plan.
    """
    if state.get("search_plan_approved", False):
        return "collect_jobs"

    # Return to the approval node so the recruiter can review or edit the plan again.
    return "approve_search_plan"


#  Route after job collection
def route_after_collection(state: Dict[str, Any]) -> str:
    """
    Decide whether to collect more postings
    or begin data processing.

    Maximum: 3 collection attempts.
    """
    target_reached = state.get("enough_postings", False)
    attempts = state.get("search_attempts", 0)
    total_postings = state.get("unique_postings", 0)

    maximum_attempts = 3

    if target_reached:
        return "process_data"

    if attempts >= maximum_attempts:

        if total_postings == 0:
            return "collection_failure"

        return "process_data"

    return "collect_jobs"



#  Route after data processing
def route_after_processing(state: Dict[str, Any]) -> str:
    """
    Continue to market analysis when processed data
    is available.
    """
    if state.get("market_analysis"):
        return "market_analysis"

    return "process_data"


#  Route after market analysis
def route_after_analysis(state: Dict[str, Any]) -> str:
    """
    Generate PDF when the final report is available.
    """
    if state.get("final_report"):
        return "generate_pdf"

    return "market_analysis"

# Route after PDF generation
def route_after_pdf(state: Dict[str, Any]) -> str:
    """
    Finish the workflow when the PDF is generated.
    """
    if state.get("pdf_path"):
        return "end"

    return "generate_pdf"
