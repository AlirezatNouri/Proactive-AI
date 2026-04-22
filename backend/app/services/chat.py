from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import FollowUpEventType
from app.observability import get_request_id
from app.repositories import ConversationRepository, FollowUpEventRepository, FollowUpRepository, UserRepository
from app.schemas import ChatRequest
from app.services.ai import AIReplyService
from app.services.followup_extractor import LLMFollowUpExtractor


class ChatService:
    def __init__(self, db: Session, extractor: LLMFollowUpExtractor | None = None) -> None:
        self.db = db
        self.user_repository = UserRepository(db)
        self.conversation_repository = ConversationRepository(db)
        self.follow_up_repository = FollowUpRepository(db)
        self.follow_up_event_repository = FollowUpEventRepository(db)
        self.ai_service = AIReplyService()
        self.extractor = extractor or LLMFollowUpExtractor()

    def handle_message(self, request: ChatRequest) -> tuple[int, str, object | None]:
        now = datetime.now(timezone.utc)
        user = self.user_repository.get_or_create(
            external_user_id=request.user_id,
            opt_in=request.opt_in,
            timezone_name=request.timezone,
        )
        ai_reply = self.ai_service.build_reply(request.message)
        conversation = self.conversation_repository.create(
            user_id=user.id,
            user_message=request.message,
            ai_reply=ai_reply,
        )

        follow_up = None
        candidate = self.extractor.extract(
            request.message,
            now=now,
            user_timezone=request.timezone,
        )
        if candidate is not None:
            follow_up = self.follow_up_repository.create(
                conversation_id=conversation.id,
                user_id=user.id,
                topic=candidate.topic,
                reason=candidate.reason,
                scheduled_for=candidate.due_at,
                outbound_message=candidate.proposed_message,
            )
            self.follow_up_event_repository.create(
                follow_up_id=follow_up.id,
                event_type=FollowUpEventType.created,
                actor="api",
                message="Follow-up candidate created from chat request.",
                request_id=get_request_id(),
                details={"topic": follow_up.topic, "due_at": follow_up.scheduled_for.isoformat()},
            )

        self.db.commit()
        if follow_up is not None:
            self.db.refresh(follow_up)
        return conversation.id, ai_reply, follow_up
