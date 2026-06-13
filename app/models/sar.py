from pydantic import BaseModel, Field


class SARInput(BaseModel):
    case_id: str = Field(..., description="Internal case identifier")
    narrative: str = Field(..., min_length=1, description="Case narrative")


class SAROutput(BaseModel):
    case_id: str
    risk_score: float
    summary: str
