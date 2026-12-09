from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class PackageUpgrade(BaseModel):
    package: str
    current_version: Optional[str] = None
    recommended_version: str
    reason: str
    has_known_vulnerabilities: bool = False
    is_unsupported: bool = False


class QualityScores(BaseModel):
    """Scores from 1 (poor) to 5 (excellent)."""

    security: int = Field(ge=1, le=5)
    code_quality: int = Field(ge=1, le=5)
    readability: int = Field(ge=1, le=5)
    error_handling: int = Field(ge=1, le=5)
    maintainability: int = Field(ge=1, le=5)
    performance: int = Field(ge=1, le=5)
    compatibility: int = Field(ge=1, le=5)
    scalability: int = Field(ge=1, le=5)

    @field_validator("*", mode="before")
    @classmethod
    def round_floats(cls, v):
        # models sometimes answer 4.0 or 4.5 instead of 4
        return round(v) if isinstance(v, float) else v


class FixOption(BaseModel):
    title: str
    explanation: str
    why_recommended: str
    original_code_snippet: Optional[str] = None
    recommended_code_snippet: Optional[str] = None
    package_upgrades: Optional[List[PackageUpgrade]] = None
    confidence: float = Field(ge=0, le=1)
    preferred: bool = False

    @field_validator("confidence", mode="before")
    @classmethod
    def normalise_confidence(cls, v):
        # models sometimes answer 85 instead of 0.85
        if isinstance(v, (int, float)) and v > 1:
            return v / 100
        return v


class AIResult(BaseModel):
    """What the AI must return. Everything is validated before it is saved or shown."""

    issue_explanation: str
    risk_description: str
    owasp_category: Optional[str] = None
    evidence: List[str] = []
    fixes: List[FixOption] = Field(min_length=1, max_length=3)
    quality_before: Optional[QualityScores] = None
    quality_after: Optional[QualityScores] = None
    human_review_notes: str = ""

    @model_validator(mode="after")
    def exactly_one_preferred(self):
        preferred = [f for f in self.fixes if f.preferred]
        if len(preferred) != 1:
            for f in self.fixes:
                f.preferred = False
            max(self.fixes, key=lambda f: f.confidence).preferred = True
        return self


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vulnerability_id: int
    model_used: Optional[str] = None
    prompt_inputs: dict = {}
    payload: AIResult
    status: str
    created_at: Optional[datetime] = None


class RecommendationResult(BaseModel):
    """Always returned (HTTP 200) so the frontend can show a friendly message when the AI fails."""

    status: Literal["success", "ai_unavailable", "invalid_response"]
    error_message: Optional[str] = None
    recommendation: Optional[RecommendationOut] = None
    disclaimer: str = (
        "AI-generated. Confidence is the AI's own estimate. "
        "Review and validate before approving; the final decision is yours."
    )