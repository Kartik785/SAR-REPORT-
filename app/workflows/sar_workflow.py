from typing import Any, TypedDict

from fastapi import APIRouter
from langgraph.graph import END, START, StateGraph

from app.agents.analysis_agent import analyze_customer_profile
from app.agents.retrieval_agent import retrieve_customer_data
from app.agents.sar_agent import generate_sar_report

router = APIRouter(tags=["sar"])


class SARWorkflowState(TypedDict, total=False):
    customer_id: int
    customer: dict[str, Any]
    transaction_history: list[dict[str, Any]]
    retrieved_pdf_context: list[dict[str, Any]]
    analysis_results: dict[str, Any]
    final_sar_report: dict[str, Any]


def retrieval_node(state: SARWorkflowState) -> SARWorkflowState:
    customer_id = state["customer_id"]
    retrieved = retrieve_customer_data(customer_id)
    return {
        "customer_id": retrieved["customer_id"],
        "customer": retrieved["customer"],
        "transaction_history": retrieved["transactions"],
        "retrieved_pdf_context": retrieved["pdf_context"],
    }


def analysis_node(state: SARWorkflowState) -> SARWorkflowState:
    analysis_results = analyze_customer_profile(
        customer_profile=state.get("customer") or {},
        transaction_history=state.get("transaction_history") or [],
        retrieved_pdf_context=state.get("retrieved_pdf_context") or [],
    )
    return {"analysis_results": analysis_results}


def sar_node(state: SARWorkflowState) -> SARWorkflowState:
    final_report = generate_sar_report(state.get("analysis_results") or {})
    return {"final_sar_report": final_report}


def build_sar_workflow_graph():
    graph = StateGraph(SARWorkflowState)
    graph.add_node("retrieval", retrieval_node)
    graph.add_node("analysis", analysis_node)
    graph.add_node("sar", sar_node)
    graph.add_edge(START, "retrieval")
    graph.add_edge("retrieval", "analysis")
    graph.add_edge("analysis", "sar")
    graph.add_edge("sar", END)
    return graph.compile()


WORKFLOW_GRAPH = build_sar_workflow_graph()


def run_sar_workflow(customer_id: int) -> dict[str, Any]:
    result = WORKFLOW_GRAPH.invoke({"customer_id": customer_id})
    return result.get("final_sar_report", {})


def run_customer_analysis_workflow(customer_id: int) -> dict[str, Any]:
    result = WORKFLOW_GRAPH.invoke({"customer_id": customer_id})
    return result.get("analysis_results", {})
