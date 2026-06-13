from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class SARAgentInput(BaseModel):
    analysis_results: dict[str, Any]


class SARReportDocument(BaseModel):
    report_title: str = Field(default="Suspicious Activity Report")
    generated_at: str
    customer_information: dict[str, Any]
    risk_summary: str
    suspicious_activity_details: list[str]
    evidence_summary: list[str]
    sar_narrative: str
    final_recommendation: str
    risk_score: float = Field(..., ge=0.0, le=1.0)


class SARLLM(Protocol):
    def invoke(self, input: Any, config: Any | None = None, **kwargs: Any) -> Any:
        ...


def get_llm(model_name: str = "gpt-4o-mini", temperature: float = 0.0) -> ChatOpenAI | None:
    try:
        return ChatOpenAI(model=model_name, temperature=temperature)
    except Exception:
        return None


def build_sar_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages(
        [
            (
                "system",
                "You are a compliance specialist writing a professional Suspicious Activity Report. "
                "Use the provided analysis results to draft a clear, formal report with customer information, "
                "evidence summary, suspicious activity details, a narrative, and a final recommendation. "
                "Return only structured output that matches the schema.",
            ),
            (
                "human",
                "Analysis results:\n{analysis_results}\n\n"
                "Create the SAR report.",
            ),
        ]
    )


def normalize_indicator_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def clean_sentence(value: Any) -> str:
    text = str(value or "").strip()
    return text[:-1] if text.endswith(".") else text


def build_fallback_sar_report(analysis_results: dict[str, Any]) -> SARReportDocument:
    customer_info = analysis_results.get("customer") or analysis_results.get("customer_profile") or {}
    computed_metrics = analysis_results.get("computed_metrics") or {}
    indicators = normalize_indicator_list(analysis_results.get("suspicious_indicators"))

    risk_score = float(analysis_results.get("risk_score") or 0.0)
    generated_at = datetime.now(timezone.utc).isoformat()

    evidence_summary = [
        f"Transaction volume assessment: {clean_sentence(analysis_results.get('transaction_volume_assessment', 'Unavailable'))}.",
        f"Income mismatch assessment: {clean_sentence(analysis_results.get('income_mismatch_assessment', 'Unavailable'))}.",
        f"Unusual activity assessment: {clean_sentence(analysis_results.get('unusual_activity_assessment', 'Unavailable'))}.",
        f"Large transfers assessment: {clean_sentence(analysis_results.get('large_transfers_assessment', 'Unavailable'))}.",
    ]

    pdf_context = analysis_results.get("pdf_context") or []
    if pdf_context:
        evidence_summary.append("Retrieved PDF context corroborates the transaction profile.")

    suspicious_activity_details = indicators or ["No explicit indicators were provided, but the analysis still warrants review."]
    indicator_text = ", ".join(indicators) if indicators else clean_sentence(suspicious_activity_details[0])

    sar_narrative = (
        f"The customer profile for {customer_info.get('name', 'the subject')} was reviewed alongside "
        f"{computed_metrics.get('transaction_count', 0)} transactions. The analysis identified a risk score of "
        f"{risk_score:.2f}, with indicators including {indicator_text}. "
        f"The observed activity is summarized in the evidence section and supports escalation for compliance review."
    )

    recommendation = (
        "Recommend filing a Suspicious Activity Report and escalating the case to compliance for review."
        if indicators or risk_score >= 0.5
        else "Recommend monitoring the account and documenting the current review.")

    return SARReportDocument(
        generated_at=generated_at,
        customer_information={
            "customer_id": customer_info.get("customer_id"),
            "name": customer_info.get("name"),
            "occupation": customer_info.get("occupation"),
            "annual_income": customer_info.get("annual_income"),
            "risk_level": customer_info.get("risk_level"),
        },
        risk_summary=analysis_results.get("risk_summary", "Risk summary unavailable."),
        suspicious_activity_details=suspicious_activity_details,
        evidence_summary=evidence_summary,
        sar_narrative=sar_narrative,
        final_recommendation=recommendation,
        risk_score=min(1.0, max(0.0, risk_score)),
    )


def attach_analysis_metadata(report: dict[str, Any], analysis_results: dict[str, Any]) -> dict[str, Any]:
    report["analysis_risk_score"] = analysis_results.get("risk_score")
    report["analysis_suspicious_indicators"] = normalize_indicator_list(analysis_results.get("suspicious_indicators"))
    report["analysis_customer_id"] = analysis_results.get("customer_id")
    return report


@dataclass(slots=True)
class SARResult:
    report: dict[str, Any]


class SARAgent:
    def __init__(self, llm: SARLLM | None = None, model_name: str = "gpt-4o-mini") -> None:
        self.llm = llm if llm is not None else get_llm(model_name=model_name)

    def generate(self, analysis_results: dict[str, Any]) -> dict[str, Any]:
        if self.llm is None:
            return attach_analysis_metadata(build_fallback_sar_report(analysis_results).model_dump(), analysis_results)

        prompt = build_sar_prompt()
        chain = prompt | self.llm.with_structured_output(SARReportDocument)
        try:
            document: SARReportDocument = chain.invoke({"analysis_results": analysis_results})
        except Exception:
            document = build_fallback_sar_report(analysis_results)

        report = document.model_dump()
        return attach_analysis_metadata(report, analysis_results)


def generate_sar_report(analysis_results: dict[str, Any]) -> dict[str, Any]:
    return SARAgent().generate(analysis_results)