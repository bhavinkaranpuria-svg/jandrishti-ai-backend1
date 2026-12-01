from datetime import datetime
from pydantic import BaseModel, Field


class DecisionRequest(BaseModel):
    decision: str = Field(pattern="^(Approved|Rejected|Request Revision|Accepted|Needs Review)$")
    comments: str | None = None
    actor: str = "demo-officer"


class InterventionCreate(BaseModel):
    recommendation_id: int | None = None
    title: str = Field(min_length=3, max_length=220)
    department: str
    district: str
    assigned_officer: str | None = None
    start_date: datetime | None = None
    target_date: datetime | None = None
    status: str = "Pending Review"
    notes: str | None = None


class InterventionUpdate(BaseModel):
    assigned_officer: str | None = None
    start_date: datetime | None = None
    target_date: datetime | None = None
    completion_date: datetime | None = None
    status: str | None = Field(default=None, pattern="^(Pending Review|Approved|In Progress|Completed|Needs Review)$")
    notes: str | None = None


class FeedbackCreate(BaseModel):
    finding_type: str = Field(pattern="^(root_cause|recommendation|classification)$")
    finding_id: int
    decision: str = Field(pattern="^(Accepted|Rejected|Needs Review)$")
    comments: str | None = None
