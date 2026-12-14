from typing import TypedDict, Optional, List, Dict, Any, Annotated
from langgraph.graph.message import add_messages

class TalentMarketState(TypedDict):
    # Conversation Memory
    messages: Annotated[list, add_messages]
    thread_id: str 

    # recruiter input
    user_request : str
    role: str
    location: str
    experience: Optional[str]
    work_mode: Optional[str]
    currency: str
    date_range: str 
    target_postings: int

    # input validation
    is_valid: bool 
    validation_errors: List[str]
    needs_clarification: bool 
    clarification_questions: List[str]
    clarification_answers: List[str] 

    # Search Planning
    search_plan: Dict[str, Any]
    search_plan_approved: bool
    search_plan_feedback: Optional[str]

    # Job Collection
    job_postings: List[Dict[str, Any]]
    total_retrieved: int
    unique_postings: int
    duplicates_removed: int
    search_attempts: int
    enough_postings: bool
    collection_status: str

    # Market Analysis
    market_analysis: Optional[Dict[str, Any]]
    analysis_batches: List[Dict[str, Any]]

    # Final Report
    final_report: Optional[Dict[str, Any]]
    pdf_path: Optional[str]

    #  Workflow Tracking
    current_step: str
    errors: List[str]
    assumptions: List[str]
    limitations: List[str]
