from contextlib import asynccontextmanager
import logging
import time

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, engine, get_db
from app.models import FollowUpEventType
from app.observability import configure_logging, generate_request_id, log_event, set_request_id, set_worker_name
from app.repositories import FollowUpEventRepository
from app.schemas import (
    ChatRequest,
    ChatResponse,
    FollowUpEventResponse,
    FollowUpEventsResponse,
    FollowUpResponse,
    HealthResponse,
)
from app.services.chat import ChatService

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    set_worker_name("api")
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://frontend:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or generate_request_id()
    set_worker_name("api")
    set_request_id(request_id)
    request.state.request_id = request_id
    started_at = time.perf_counter()
    log_event(
        logger,
        logging.INFO,
        "request started",
        event_type="http_request_started",
        method=request.method,
        path=request.url.path,
    )
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    log_event(
        logger,
        logging.INFO,
        "request completed",
        event_type="http_request_completed",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=round((time.perf_counter() - started_at) * 1000, 2),
    )
    return response


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request, db: Session = Depends(get_db)) -> ChatResponse:
    conversation_id, ai_reply, follow_up = ChatService(db).handle_message(request)
    response_follow_up = (
        FollowUpResponse.model_validate(
            {
                "id": follow_up.id,
                "topic": follow_up.topic,
                "reason": follow_up.reason,
                "due_at": follow_up.scheduled_for,
                "proposed_message": follow_up.outbound_message,
                "status": follow_up.status.value,
            }
        )
        if follow_up is not None
        else None
    )
    return ChatResponse(
        conversation_id=conversation_id,
        ai_reply=ai_reply,
        follow_up=response_follow_up,
        request_id=http_request.state.request_id,
    )


@app.get("/admin/follow-up-events", response_model=FollowUpEventsResponse)
def list_follow_up_events(http_request: Request, db: Session = Depends(get_db)) -> FollowUpEventsResponse:
    repository = FollowUpEventRepository(db)
    events = repository.list_recent(limit=200)
    if events:
        repository.create(
            follow_up_id=events[0].follow_up_id,
            event_type=FollowUpEventType.admin_viewed,
            actor="admin",
            message="Admin events page viewed.",
            request_id=http_request.state.request_id,
            details={"count": len(events)},
        )
        db.commit()
    return FollowUpEventsResponse(events=[FollowUpEventResponse.model_validate(event) for event in events])
