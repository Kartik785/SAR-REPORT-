from dataclasses import dataclass


@dataclass
class TriageResult:
    case_id: str
    risk_score: float
    summary: str


class TriageAgent:
    def analyze(self, case_id: str, narrative: str) -> TriageResult:
        return TriageResult(
            case_id=case_id,
            risk_score=0.5,
            summary=narrative.strip()[:500],
        )
