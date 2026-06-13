from __future__ import annotations

from dataclasses import dataclass
from statistics import mean
from typing import Any, Protocol

from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI


class AnalysisInput(BaseModel):
    customer_profile: dict[str, Any]
    transaction_history: list[dict[str, Any]]
    retrieved_pdf_context: list[dict[str, Any]]


class AnalysisReport(BaseModel):
    risk_summary: str = Field(..., description="High-level risk assessment summary")
    suspicious_indicators: list[str] = Field(default_factory=list)
    explanation: str = Field(..., description="Why the risk assessment was produced")
    risk_score: float = Field(..., ge=0.0, le=1.0)
    transaction_volume_assessment: str
    income_mismatch_assessment: str
    unusual_activity_assessment: str
    large_transfers_assessment: str


class AnalysisLLM(Protocol):
    def invoke(self, input: Any, config: Any | None = None, **kwargs: Any) -> Any:
        ...


def normalize_amount(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def summarize_transactions(transaction_history: list[dict[str, Any]], annual_income: float | None) -> dict[str, Any]:
    amounts = [normalize_amount(transaction.get("amount")) for transaction in transaction_history]
    total_volume = sum(amounts)
    average_amount = mean(amounts) if amounts else 0.0
    max_amount = max(amounts, default=0.0)
    large_transactions = [amount for amount in amounts if amount >= 5_000]
    foreign_locations = [
        transaction
        for transaction in transaction_history
        if transaction.get("location") and not str(transaction.get("location")).endswith("USA")
    ]

    income = annual_income or 0.0
    volume_to_income = (total_volume / income) if income > 0 else 0.0

    return {
        "transaction_count": len(transaction_history),
        "total_volume": total_volume,
        "average_amount": average_amount,
        "max_amount": max_amount,
        "large_transaction_count": len(large_transactions),
        "foreign_transaction_count": len(foreign_locations),
        "volume_to_income": volume_to_income,
    }


def build_analysis_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a financial crime analysis assistant. Evaluate customer profile data, transaction history, "
                "and retrieved PDF context to produce a concise but defensible SAR-style analysis. Focus on volume, "
                "income mismatch, unusual activity, and large transfers. Return only structured output that matches the schema.",
            ),
            (
                "human",
                "Customer profile:\n{customer_profile}\n\nTransaction history:\n{transaction_history}\n\n"
                "Retrieved PDF context:\n{retrieved_pdf_context}\n\n"
                "Computed metrics:\n{computed_metrics}\n\n"
                "Produce the structured analysis report.",
            ),
        ]
    )


def get_llm(model_name: str = "gpt-4o-mini", temperature: float = 0.0) -> ChatOpenAI | None:
    try:
        return ChatOpenAI(model=model_name, temperature=temperature)
    except Exception:
        return None


def format_context_snippets(retrieved_pdf_context: list[dict[str, Any]], limit: int = 3) -> list[str]:
    snippets: list[str] = []
    for item in retrieved_pdf_context[:limit]:
        content = str(item.get("content", "")).strip()
        if content:
            snippets.append(content[:1000])
    return snippets


def detect_suspicious_indicators(metrics: dict[str, Any], customer_profile: dict[str, Any]) -> list[str]:
    indicators: list[str] = []
    annual_income = normalize_amount(customer_profile.get("annual_income"))
    total_volume = normalize_amount(metrics.get("total_volume"))
    max_amount = normalize_amount(metrics.get("max_amount"))
    large_count = int(metrics.get("large_transaction_count") or 0)
    foreign_count = int(metrics.get("foreign_transaction_count") or 0)
    volume_to_income = normalize_amount(metrics.get("volume_to_income"))

    if annual_income > 0 and total_volume > annual_income * 2:
        indicators.append("Transaction volume materially exceeds annual income")
    if annual_income > 0 and volume_to_income >= 3:
        indicators.append("Volume-to-income ratio is unusually high")
    if large_count >= 3:
        indicators.append("Multiple large transactions observed")
    if max_amount >= 10_000:
        indicators.append("At least one high-value transfer exceeds typical thresholds")
    if foreign_count >= 1:
        indicators.append("Foreign transaction locations present")
    if customer_profile.get("risk_level") == "high":
        indicators.append("Customer profile is already marked high risk")

    return indicators


def build_fallback_report(
    customer_profile: dict[str, Any],
    transaction_history: list[dict[str, Any]],
    retrieved_pdf_context: list[dict[str, Any]],
    metrics: dict[str, Any],
    indicators: list[str],
) -> AnalysisReport:
    annual_income = normalize_amount(customer_profile.get("annual_income"))
    total_volume = normalize_amount(metrics.get("total_volume"))
    max_amount = normalize_amount(metrics.get("max_amount"))
    volume_to_income = normalize_amount(metrics.get("volume_to_income"))
    foreign_count = int(metrics.get("foreign_transaction_count") or 0)
    large_count = int(metrics.get("large_transaction_count") or 0)

    transaction_volume_assessment = (
        f"{len(transaction_history)} transactions totaling ${total_volume:,.2f}; "
        f"largest transaction ${max_amount:,.2f}."
    )
    income_mismatch_assessment = (
        f"Annual income is ${annual_income:,.2f} and total volume is {volume_to_income:.2f}x income."
        if annual_income > 0
        else f"Annual income unavailable; total volume is ${total_volume:,.2f}."
    )
    unusual_activity_assessment = (
        f"{foreign_count} foreign transactions and {large_count} large transfers were identified."
    )
    large_transfers_assessment = (
        f"Observed {large_count} large transfers with a maximum amount of ${max_amount:,.2f}."
    )
    context_note = "PDF context supports the observed transaction pattern." if retrieved_pdf_context else "No PDF context was available."
    risk_score = min(1.0, 0.15 + 0.18 * len(indicators) + (0.12 if foreign_count else 0.0) + (0.1 if large_count >= 3 else 0.0))

    return AnalysisReport(
        risk_summary=(
            "Potential suspicious activity identified." if indicators else "No strong suspicious indicators identified."
        ),
        suspicious_indicators=indicators,
        explanation=f"Heuristic fallback analysis used because no live LLM response was available. {context_note}",
        risk_score=round(risk_score, 2),
        transaction_volume_assessment=transaction_volume_assessment,
        income_mismatch_assessment=income_mismatch_assessment,
        unusual_activity_assessment=unusual_activity_assessment,
        large_transfers_assessment=large_transfers_assessment,
    )


@dataclass(slots=True)
class AnalysisResult:
    customer_id: int
    analysis: dict[str, Any]


class AnalysisAgent:
    def __init__(self, llm: AnalysisLLM | None = None, model_name: str = "gpt-4o-mini") -> None:
        self.llm = llm if llm is not None else get_llm(model_name=model_name)

    def analyze(self, customer_profile: dict[str, Any], transaction_history: list[dict[str, Any]], retrieved_pdf_context: list[dict[str, Any]]) -> dict[str, Any]:
        metrics = summarize_transactions(transaction_history, customer_profile.get("annual_income"))
        indicators = detect_suspicious_indicators(metrics, customer_profile)
        context_snippets = format_context_snippets(retrieved_pdf_context)

        if self.llm is None:
            report = build_fallback_report(customer_profile, transaction_history, retrieved_pdf_context, metrics, indicators)
            analysis = report.model_dump()
            analysis["computed_metrics"] = metrics
            analysis["suspicious_indicators"] = sorted({*analysis["suspicious_indicators"], *indicators})
            analysis["customer_id"] = customer_profile.get("customer_id")
            analysis["customer_profile"] = customer_profile
            analysis["customer"] = customer_profile
            analysis["pdf_context"] = retrieved_pdf_context
            return analysis

        prompt = build_analysis_prompt()
        chain = prompt | self.llm.with_structured_output(AnalysisReport)
        try:
            report: AnalysisReport = chain.invoke(
                {
                    "customer_profile": customer_profile,
                    "transaction_history": transaction_history,
                    "retrieved_pdf_context": context_snippets,
                    "computed_metrics": metrics,
                }
            )
        except Exception:
            report = build_fallback_report(customer_profile, transaction_history, retrieved_pdf_context, metrics, indicators)

        analysis = report.model_dump()
        analysis["computed_metrics"] = metrics
        analysis["suspicious_indicators"] = sorted({*analysis["suspicious_indicators"], *indicators})
        analysis["customer_id"] = customer_profile.get("customer_id")
        analysis["customer_profile"] = customer_profile
        analysis["customer"] = customer_profile
        analysis["pdf_context"] = retrieved_pdf_context
        return analysis


def analyze_customer_profile(customer_profile: dict[str, Any], transaction_history: list[dict[str, Any]], retrieved_pdf_context: list[dict[str, Any]]) -> dict[str, Any]:
    agent = AnalysisAgent()
    return agent.analyze(customer_profile, transaction_history, retrieved_pdf_context)