from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import Conversation, FollowUp, FollowUpBlockReason, FollowUpEvent, FollowUpStatus, UserProfile
from app.services.workers import NotificationService, SchedulerService


def seed_follow_up(db_session: Session, *, opt_in: bool, timezone_name: str = "UTC") -> FollowUp:
    user = UserProfile(user_id="worker-user", opt_in=opt_in, timezone=timezone_name)
    db_session.add(user)
    db_session.flush()

    conversation = Conversation(user_id=user.id, user_message="hello", ai_reply="reply")
    db_session.add(conversation)
    db_session.flush()

    follow_up = FollowUp(
        conversation_id=conversation.id,
        user_id=user.id,
        topic="Hello follow-up",
        reason="The user may need a follow-up on the earlier exchange.",
        outbound_message="Checking back in",
        scheduled_for=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    db_session.add(follow_up)
    db_session.commit()
    db_session.refresh(follow_up)
    return follow_up


def test_scheduler_blocks_send_when_user_not_opted_in(db_session: Session) -> None:
    seed_follow_up(db_session, opt_in=False)

    updated = SchedulerService().run_once()

    assert updated == 1
    follow_up = db_session.query(FollowUp).one()
    assert follow_up.status == FollowUpStatus.blocked
    assert follow_up.last_block_reason == FollowUpBlockReason.opt_in_required
    assert db_session.query(FollowUpEvent).count() == 1


def test_notification_sends_pending_follow_up(db_session: Session) -> None:
    follow_up = seed_follow_up(db_session, opt_in=True)
    follow_up.status = FollowUpStatus.pending
    db_session.commit()

    sent = NotificationService().run_once()

    assert sent == 1
    stored = db_session.query(FollowUp).one()
    assert stored.status == FollowUpStatus.sent
    assert stored.sent_at is not None
    assert db_session.query(FollowUpEvent).count() == 1
