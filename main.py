import uuid
from pathlib import Path
from typing import Any, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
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
        "analysis_batches": [],
        "final_report": None,
        "pdf_path": None,
        "current_step": "starting",
        "errors": [],
        "assumptions": [],
        "limitations": []
    }

    config = {"configurable": {"thread_id": thread_id}}
    result = app_graph.invoke(initial_state, config=config)
    return {"thread_id": thread_id,"result": result}


def resume_market_research(thread_id: str, recruiter_response: Any):
    config = {"configurable": {"thread_id": thread_id}}
    result = app_graph.invoke(Command(resume=recruiter_response),config=config)
    return {"thread_id": thread_id,"result": result}


app = FastAPI(title="Talent Market Scout Agent",version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:7860","http://localhost:7860"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

class ResearchRequest(BaseModel):
    role: str
    location: str
    experience: Optional[str] = None
    work_mode: str = "Any"
    employment_type: str = "Any"
    currency: str = "INR"
    date_range: str = "Last 30 days"
    target_postings: int = 100


class ResumeRequest(BaseModel):
    thread_id: str
    recruiter_response: Any


@app.get("/")
def home():
    return {"message": "Welcome to Talent Market Scout Agent","status": "running"}


@app.post("/api/research/start")
def start_research(request: ResearchRequest):
    try:
        response = start_market_research(request.model_dump())
        result = response["result"]
        return {
            "thread_id": response["thread_id"],
            "interrupt": [str(item.value)for item in result.get("__interrupt__", [])],
            "status": result.get("current_step"),
            "pdf_ready": bool(result.get("pdf_path"))
        }
    except Exception as error:
        raise HTTPException(status_code=500,detail=str(error))


@app.post("/api/research/resume")
def resume_research(request: ResumeRequest):
    try:
        response = resume_market_research(thread_id=request.thread_id,recruiter_response=request.recruiter_response)
        result = response["result"]
        return {
            "thread_id": response["thread_id"],
            "interrupt": [str(item.value)for item in result.get("__interrupt__", [])],
            "status": result.get("current_step"),
            "pdf_ready": bool(result.get("pdf_path"))
        }

    except Exception as error:
        raise HTTPException(status_code=500,detail=str(error))

@app.get("/api/research/report/{thread_id}")
def download_report(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}

    snapshot = app_graph.get_state(config)
    pdf_path = snapshot.values.get("pdf_path")

    if not pdf_path:
        raise HTTPException(status_code=404,detail="Report is not available.")

    report_path = Path(pdf_path).resolve()
    reports_directory = Path("reports").resolve()

    if not report_path.is_relative_to(reports_directory) or not report_path.is_file():
        raise HTTPException(status_code=404,detail="Report file not found.")

    return FileResponse(path=str(report_path),media_type="application/pdf",filename=report_path.name)
