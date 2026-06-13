from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from app.agents.retrieval_agent import load_customer_record, load_customer_transactions, retrieve_customer_data
from app.database.connection import get_session
from app.database.models import Customer, Transaction
from app.services.health import router as health_router
from app.workflows.sar_workflow import run_customer_analysis_workflow, run_sar_workflow


class CustomerResponse(BaseModel):
    customer: dict[str, Any] | None


class TransactionListResponse(BaseModel):
    customer_id: int
    transactions: list[dict[str, Any]]


class AnalysisResponse(BaseModel):
    customer_id: int
    analysis_results: dict[str, Any]


class SARReportResponse(BaseModel):
    customer_id: int
    sar_report: dict[str, Any]


class DashboardStatsResponse(BaseModel):
    total_customers: int
    total_transactions: int


api_router = APIRouter(tags=["api"])


@api_router.get("/customer/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: int) -> CustomerResponse:
    customer = load_customer_record(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    return CustomerResponse(customer={
        "customer_id": customer.customer_id,
        "name": customer.name,
        "occupation": customer.occupation,
        "annual_income": customer.annual_income,
        "risk_level": customer.risk_level,
    } if customer else None)


@api_router.get("/transactions/{customer_id}", response_model=TransactionListResponse)
def get_transactions(customer_id: int) -> TransactionListResponse:
    customer = load_customer_record(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    transactions = load_customer_transactions(customer_id)
    return TransactionListResponse(
        customer_id=customer_id,
        transactions=[{
            "transaction_id": transaction.transaction_id,
            "customer_id": transaction.customer_id,
            "amount": transaction.amount,
            "transaction_type": transaction.transaction_type,
            "location": transaction.location,
            "timestamp": transaction.timestamp.isoformat() if transaction.timestamp else None,
        } for transaction in transactions],
    )


@api_router.post("/analyze/{customer_id}", response_model=AnalysisResponse)
def analyze_customer(customer_id: int) -> AnalysisResponse:
    retrieved = retrieve_customer_data(customer_id)
    if retrieved["customer"] is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    analysis_results = run_customer_analysis_workflow(customer_id)
    return AnalysisResponse(customer_id=customer_id, analysis_results=analysis_results)


@api_router.post("/generate-sar/{customer_id}", response_model=SARReportResponse)
def generate_sar(customer_id: int) -> SARReportResponse:
    retrieved = retrieve_customer_data(customer_id)
    if retrieved["customer"] is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    sar_report = run_sar_workflow(customer_id)
    return SARReportResponse(customer_id=customer_id, sar_report=sar_report)


@api_router.get("/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats() -> DashboardStatsResponse:
    with get_session() as session:
        total_customers = session.scalar(select(func.count()).select_from(Customer)) or 0
        total_transactions = session.scalar(select(func.count()).select_from(Transaction)) or 0

    return DashboardStatsResponse(
        total_customers=int(total_customers),
        total_transactions=int(total_transactions),
    )


def create_app() -> FastAPI:
    app = FastAPI(
        title="SAR System",
        version="0.1.0",
        description="AI-powered Suspicious Activity Report system",
    )
    app.include_router(health_router)
    app.include_router(api_router)
    return app
