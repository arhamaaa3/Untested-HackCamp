from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict


class ScanCreate(BaseModel):
    repository_id: int
    scan_type: Literal["open_source", "source_only", "full"] = "full"


class ScanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repository_id: int
    scan_type: str
    status: str
    progress: int
    issues_found: int
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None