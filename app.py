import uuid
import gradio as gr

from typing import Any, Optional
from langgraph.types import Command
from graph.graph import get_graph
from schema.input_schema import HiringRequest

app_graph = get_graph()


def start_market_research(request_data: dict, thread_id: Optional[str] = None):
    if thread_id is None:
        thread_id = str(uuid.uuid4())

    request = HiringRequest.model_validate(request_data)

    initial_state = {
        "messages": [],
        "user_request": request.model_dump_json(),
        "role": request.role,
        "location": request.location,
        "experience": request.experience,
        "work_mode": request.work_mode,
        "employment_type": request.employment_type,
        "currency": request.currency,
        "date_range": request.date_range,
        "target_postings": request.target_postings,
        "is_valid": False,
        "validation_errors": [],
        "needs_clarification": False,
        "clarification_questions": [],
        "clarification_answers": [],
        "search_plan": {},
        "search_plan_approved": False,
        "search_plan_feedback": None,
        "job_postings": [],
        "total_retrieved": 0,
        "unique_postings": 0,
        "duplicates_removed": 0,
        "search_attempts": 0,
        "enough_postings": False,
        "collection_status": "not_started",
        "market_analysis": None,
        "final_report": None,
        "pdf_path": None,
        "current_step": "starting",
        "errors": [],
        "assumptions": [],
        "limitations": []
    }

    config = {"configurable": {"thread_id": thread_id}}
    result = app_graph.invoke(initial_state, config=config)
    return {"thread_id": thread_id, "result": result}


def resume_market_research(thread_id: str, recruiter_response: Any):
    config = {"configurable": {"thread_id": thread_id}}
    result = app_graph.invoke(Command(resume=recruiter_response), config=config)
    return {"thread_id": thread_id, "result": result}


def get_interrupt_message(result):
    interrupts = result.get("__interrupt__", [])

    if not interrupts:
        return None

    messages = []
    for item in interrupts:
        value = getattr(item, "value", item)

        if isinstance(value, dict):
            message = (value.get("question") or value.get("message") or str(value))
        else:
            message = str(value)

        messages.append(message)
    return "\n".join(messages)


def start_research(role, location, experience, work_mode, employment_type, currency, date_range, target_postings):
    if not role or not location:
        return ([{"role": "assistant", "content": "Please enter both the job role and location."}], None, "Waiting for input", None)

    request_data = {
        "role": role,
        "location": location,
        "experience": experience or None,
        "work_mode": work_mode,
        "employment_type": employment_type,
        "currency": currency,
        "date_range": date_range,
        "target_postings": int(target_postings)
    }

    try:
        response = start_market_research(request_data)
        thread_id = response["thread_id"]
        result = response["result"]
        interrupt_message = get_interrupt_message(result)

        if interrupt_message:
            assistant_message = ("I need your input before continuing:\n\n" + interrupt_message)
            status = "Waiting for recruiter input"

        elif result.get("pdf_path"):
            assistant_message = ("Market research is complete. Your PDF report is ready.")
            status = "Completed"

        elif result.get("current_step") == "collection_failed":
            assistant_message = ("I could not collect any job postings. Please review the search criteria.")
            status = "Collection failed"

        else:
            assistant_message = ("The workflow is running, but no final report is available yet.")
            status = "In progress"

        return (
            [
                {"role": "user", "content": f"Research request: {role} in {location}"},
                {"role": "assistant", "content": assistant_message}
            ],
            thread_id,
            status,
            result.get("pdf_path")
        )

    except Exception as error:
        return ([{"role": "assistant", "content": f"Error: {str(error)}"}], None, "Error", None)


def get_pending_interrupt_type(thread_id: str):
    """
    Read the current paused interrupt from the graph state
    so we know what format the response must be.
    """
    try:
        graph = get_graph()
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = graph.get_state(config)
        interrupts = snapshot.tasks[0].interrupts if snapshot.tasks else []
        if interrupts:
            value = getattr(interrupts[0], "value", {})
            if isinstance(value, dict):
                return value.get("type"), value
    except Exception:
        pass
    return None, {}


def build_recruiter_response(user_message: str, interrupt_type, interrupt_value: dict):
    """
    Convert plain recruiter text into the structured dict
    each interrupt node expects.
    """
    if interrupt_type == "search_plan_approval":
        text = user_message.strip().lower()
        approved = text in ("yes", "approve", "approved", "ok", "okay", "looks good", "good", "proceed", "confirm", "y")
        return {
            "approved": approved,
            "search_plan": interrupt_value.get("search_plan", {}),
            "feedback": None if approved else user_message.strip()
        }

    # For clarification / input-correction interrupts just return the text as-is.
    return user_message


def continue_research(user_message, chat_history, thread_id):
    """
    Resumes a paused workflow with recruiter input.
    """
    if not thread_id:
        return (chat_history, "No active workflow", None, "")

    if not user_message.strip():
        return (chat_history, "Waiting for input", None, "")

    interrupt_type, interrupt_value = get_pending_interrupt_type(thread_id)
    recruiter_response = build_recruiter_response(user_message, interrupt_type, interrupt_value)

    try:
        response = resume_market_research(thread_id=thread_id, recruiter_response=recruiter_response)
        result = response["result"]
        interrupt_message = get_interrupt_message(result)

        if interrupt_message:
            assistant_message = ("I need another response before continuing:\n\n" + interrupt_message)
            status = "Waiting for recruiter input"
        elif result.get("pdf_path"):
            assistant_message = ("Your market research report has been generated.")
            status = "Completed"
        elif result.get("current_step") == "collection_failed":
            assistant_message = ("Job collection failed. Please revise your search criteria.")
            status = "Collection failed"
        else:
            assistant_message = "The workflow is still in progress."
            status = "In progress"

        updated_history = chat_history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": assistant_message}
        ]

        return (updated_history, status, result.get("pdf_path"), "")

    except Exception as error:
        updated_history = chat_history + [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": f"Error: {str(error)}"}
        ]

        return (updated_history, "Error", None, "")

with gr.Blocks(title="Talent Market Scout Agent") as demo:
    gr.Markdown(
        """
        # Talent Market Scout Agent

        ### AI-Powered Recruitment Market Research

        Enter your hiring requirements to generate an
        evidence-backed talent market report.
        """
    )

    thread_state = gr.State(None)

    with gr.Row():
        with gr.Column(scale=1):
            gr.Markdown("### Hiring Requirements")
            role = gr.Textbox(label="Job Role", placeholder="Example: AI Engineer")
            location = gr.Textbox(label="Location", placeholder="Example: Bangalore")
            experience = gr.Textbox(label="Experience", placeholder="Example: 0-2 years")
            work_mode = gr.Dropdown(
                choices=["Any", "Remote", "Hybrid", "On-site"],
                value="Any",
                label="Work Mode"
            )
            employment_type = gr.Dropdown(
                choices=[
                    "Any",
                    "Full-time",
                    "Part-time",
                    "Contract",
                    "Internship"
                ],
                value="Full-time",
                label="Employment Type"
            )

            currency = gr.Dropdown(
                choices=["INR", "USD", "EUR", "GBP"],
                value="INR",
                label="Preferred Currency"
            )

            date_range = gr.Dropdown(
                choices=[
                    "Last 7 days",
                    "Last 30 days",
                    "Last 90 days"
                ],
                value="Last 30 days",
                label="Job Posting Date Range"
            )

            target_postings = gr.Slider(
                minimum=10,
                maximum=500,
                value=100,
                step=10,
                label="Target Job Postings"
            )

            start_button = gr.Button("Start Market Research", variant="primary")

        with gr.Column(scale=2):
            gr.Markdown("### Recruiter Assistant")
            chatbot = gr.Chatbot(label="Talent Market Scout", height=430)
            status = gr.Textbox(label="Workflow Status", value="Waiting for input", interactive=False)
            response_input = gr.Textbox(
                label="Your Response",
                placeholder="Answer the question or review the search plan...",
                lines=3
            )
            resume_button = gr.Button("Submit Response", variant="primary")
            pdf_output = gr.File(label="Download Market Research Report", visible=True)

    # Start the workflow.
    start_button.click(
        fn=start_research,
        inputs=[role, location, experience, work_mode, employment_type, currency, date_range, target_postings],
        outputs=[chatbot, thread_state, status, pdf_output]
    )

    # Resume after recruiter input.
    resume_button.click(
        fn=continue_research,
        inputs=[response_input, chatbot, thread_state],
        outputs=[chatbot, status, pdf_output, response_input]
    )

app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    demo.launch()
