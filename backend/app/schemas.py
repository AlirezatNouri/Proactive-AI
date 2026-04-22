from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1)
    opt_in: bool = False
    timezone: str = "UTC"


class FollowUpResponse(BaseModel):
    id: int
    topic: str
    reason: str
    due_at: datetime
    proposed_message: str
    status: str

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class ChatResponse(BaseModel):
    conversation_id: int
    ai_reply: str
    follow_up: FollowUpResponse | None
    request_id: str


class FollowUpEventResponse(BaseModel):
    id: int
    follow_up_id: int
    event_type: str
    request_id: str | None
    actor: str
    message: str
    details_json: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FollowUpEventsResponse(BaseModel):
    events: list[FollowUpEventResponse]


class HealthResponse(BaseModel):
    status: str = "ok"
