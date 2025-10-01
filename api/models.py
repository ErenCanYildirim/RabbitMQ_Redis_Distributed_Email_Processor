from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class EmailSubmitRequest(BaseModel):
    from_email: str = Field(alias="from", default="user@example.com")
    to: str = "support@example.com"
    subject: str = "Test Email"
    body: str = "This is a test email body"

    class Config:
        populate_by_name = True


class TaskSubmitResponse(BaseModel):
    task_id: str
    status: str
    message: str = "Task submitted successfully"
