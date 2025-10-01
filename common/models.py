from pydantic import BaseModel
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum


class TaskStatus(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class EmailRequest(BaseModel):
    from_email: str
    to: str
    subject: str
    body: str


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    results: Optional[Dict[str, Any]] = {}
    created_at: Optional[datetime] = None


class ServiceMessage(BaseModel):
    task_id: str
    email: EmailRequest
    timestamp: float


class ResultMessage(BaseModel):
    task_id: str
    service: str
    result: Dict[str, Any]
    processing_time_ms: int
    status: str = "success"
