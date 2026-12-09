from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from security_scan_centre.schemas.recommendation import RecommendationOut
from security_scan_centre.schemas.vulnerability import VulnerabilityOut


class ProposalCreate(BaseModel):
    recommendation_id: int
    fix_index: int = Field(default=0, ge=0)

class ProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recommendation_id: int
    fix_index: int
    status: str
    file_path: str
    original_code: str
    proposed_code: str
    diff: str
    created_at: Optional[datetime] = None

class ValidationCheck(BaseModel):
    name: str
    status: Literal["Passed", "Failed", "Requires review"]
    detail: str = ""

class ValidationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    proposal_id: int
    overall: Literal[
        "Queued",
        "Running",
        "Passed",
        "Failed",
        "Requires review"
    ]
    checks: List[ValidationCheck]
    created_at: Optional[datetime] = None

class ApprovalCreate(BaseModel):
    decision: Literal["approve", "reject"]
    reviewer: str = Field(min_length=1, max_length=100)
    comments: str = ""
    override_validation: bool = False

class ApprovalOut(ApprovalCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    proposal_id: int
    created_at: Optional[datetime] = None

class WorkbenchOut(BaseModel):
    vulnerability: VulnerabilityOut
    recommendation: Optional[RecommendationOut] = None
    proposals: List[ProposalOut]=[]
    latest_validation: Optional[ValidationOut] = None