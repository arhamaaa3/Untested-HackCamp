
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    path: str = Field(min_length=1)
    url: Optional[str] = Field(
        default=None,
        max_length=2048
    )


class RepositoryOut(BaseModel):
    id: int
    name: str
    path: str
    health_score: int
    status: str
    last_scan_at: Optional[datetime] = None
    open_vulnerabilities: int = 0
    by_severity: dict = Field(default_factory=dict)
