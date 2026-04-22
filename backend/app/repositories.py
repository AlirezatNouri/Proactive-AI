import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Conversation, FollowUp, FollowUpEvent, FollowUpEventType, FollowUpStatus, UserProfile


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_or_create(self, *, external_user_id: str, opt_in: bool, timezone_name: str) -> UserProfile:
        user = self.db.execute(select(UserProfile).where(UserProfile.user_id == external_user_id)).scalar_one_or_none()
        if user is None:
            user = UserProfile(user_id=external_user_id, opt_in=opt_in, timezone=timezone_name)
            self.db.add(user)
            self.db.flush()
            return user

        user.opt_in = opt_in
        user.timezone = timezone_name
        self.db.flush()
        return user


class ConversationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, *, user_id: int, user_message: str, ai_reply: str) -> Conversation:
        conversation = Conversation(user_id=user_id, user_message=user_message, ai_reply=ai_reply)
        self.db.add(conversation)
        self.db.flush()
        return conversation


class FollowUpRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        conversation_id: int,
        user_id: int,
        topic: str,
        reason: str,
        scheduled_for: datetime,
        outbound_message: str,
    ) -> FollowUp:
        follow_up = FollowUp(
            conversation_id=conversation_id,
            user_id=user_id,
            topic=topic,
            reason=reason,
            scheduled_for=scheduled_for,
            outbound_message=outbound_message,
        )
        self.db.add(follow_up)
        self.db.flush()
        return follow_up

    def get_due_scheduled(self, now: datetime) -> list[FollowUp]:
        stmt: Select[tuple[FollowUp]] = (
            select(FollowUp)
            .where(FollowUp.status == FollowUpStatus.scheduled, FollowUp.scheduled_for <= now)
            .order_by(FollowUp.scheduled_for.asc())
        )
        return list(self.db.execute(stmt).scalars())

    def get_pending(self) -> list[FollowUp]:
        stmt = select(FollowUp).where(FollowUp.status == FollowUpStatus.pending).order_by(FollowUp.scheduled_for.asc())
        return list(self.db.execute(stmt).scalars())

    def count_sent_since(self, *, user_id: int, since: datetime) -> int:
        stmt = select(func.count(FollowUp.id)).where(
            FollowUp.user_id == user_id,
            FollowUp.status == FollowUpStatus.sent,
            FollowUp.sent_at >= since,
        )
        return int(self.db.execute(stmt).scalar_one())

    @staticmethod
    def week_window_start(now: datetime) -> datetime:
        return now.astimezone(timezone.utc) - timedelta(days=7)


class FollowUpEventRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        follow_up_id: int,
        event_type: FollowUpEventType,
        actor: str,
        message: str,
        request_id: str | None,
        details: dict | None = None,
    ) -> FollowUpEvent:
        event = FollowUpEvent(
            follow_up_id=follow_up_id,
            event_type=event_type,
            actor=actor,
            message=message,
            request_id=request_id,
            details_json=json.dumps(details) if details is not None else None,
        )
        self.db.add(event)
        self.db.flush()
        return event

    def list_recent(self, limit: int = 100) -> list[FollowUpEvent]:
        stmt = select(FollowUpEvent).order_by(FollowUpEvent.created_at.desc()).limit(limit)
        return list(self.db.execute(stmt).scalars())
