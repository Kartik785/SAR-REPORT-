from app.agents.triage_agent import TriageAgent
from app.models.sar import SARInput, SAROutput


class ReportService:
    def __init__(self, agent: TriageAgent | None = None) -> None:
        self.agent = agent or TriageAgent()

    def generate_report(self, payload: SARInput) -> SAROutput:
        result = self.agent.analyze(payload.case_id, payload.narrative)
        return SAROutput(
            case_id=result.case_id,
            risk_score=result.risk_score,
            summary=result.summary,
        )
