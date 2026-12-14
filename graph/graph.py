from langgraph.graph import StateGraph, START, END
from graph.state import TalentMarketState
from graph.nodes import validate_request_node,create_search_plan_node,approve_search_plan_node,collect_jobs_node,process_data_node,market_analysis_node,generate_pdf_node
from graph.routes import route_after_validation, route_after_approval,route_after_collection
from memory.checkpointer import get_checkpointer

def collection_failure_node(state: TalentMarketState):
    """
    Handles the situation where no job postings
    could be collected after the maximum attempts.
    """
    errors = state.get("errors", [])
    errors.append(
        "Unable to collect sufficient job postings. "
        "Try changing the role, location, or search criteria."
    )

    return {
        "errors": errors,
        "current_step": "collection_failed",
        "collection_status": "failed"
    }


def build_graph():
    # Create the workflow using the shared state schema.
    workflow = StateGraph(TalentMarketState)

    workflow.add_node("validate_request", validate_request_node)
    workflow.add_node("create_search_plan",create_search_plan_node)
    workflow.add_node("approve_search_plan",approve_search_plan_node)
    workflow.add_node("collect_jobs",collect_jobs_node)
    workflow.add_node("process_data",process_data_node)
    workflow.add_node("market_analysis",market_analysis_node)
    workflow.add_node("generate_pdf",generate_pdf_node)
    workflow.add_node("collection_failure",collection_failure_node)

    workflow.add_edge(START,"validate_request")

    workflow.add_conditional_edges("validate_request", route_after_validation,
        {
            "create_search_plan": "create_search_plan",
            "validate_request": "validate_request"
        }
    )
    workflow.add_edge("create_search_plan","approve_search_plan")

    # Wait for recruiter approval.
    workflow.add_conditional_edges("approve_search_plan", route_after_approval,
        {
            "collect_jobs": "collect_jobs",
            "approve_search_plan": "approve_search_plan"
        }
    )

    # Collect job postings.
    workflow.add_conditional_edges("collect_jobs",route_after_collection,
        {
            "process_data": "process_data",
            "collect_jobs": "collect_jobs",
            "collection_failure": "collection_failure"
        }
    )

    workflow.add_edge("process_data","market_analysis")
    workflow.add_edge("market_analysis","generate_pdf")
    workflow.add_edge("generate_pdf",END)
    workflow.add_edge("collection_failure",END)

    compiled_graph = workflow.compile(checkpointer=get_checkpointer())

    return compiled_graph

app_graph = build_graph()

def get_graph():
    return app_graph
