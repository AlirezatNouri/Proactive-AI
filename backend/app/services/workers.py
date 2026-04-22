from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.models import FollowUpEventType, FollowUpStatus, UserProfile
from app.observability import generate_request_id, log_event, set_request_id, set_worker_name
from app.repositories import FollowUpEventRepository, FollowUpRepository
from app.services.policy import FollowUpPolicyService


logger = logging.getLogger(__name__)


class SchedulerService:
    def run_once(self) -> int:
        now = datetime.now(timezone.utc)
        updated = 0
        set_worker_name("scheduler")
        set_request_id(generate_request_id())
        with SessionLocal() as db:
            follow_up_repository = FollowUpRepository(db)
            event_repository = FollowUpEventRepository(db)
            policy_service = FollowUpPolicyService(follow_up_repository)

            for follow_up in follow_up_repository.get_due_scheduled(now):
                user = db.execute(select(UserProfile).where(UserProfile.id == follow_up.user_id)).scalar_one()
                result = policy_service.evaluate(user=user, follow_up=follow_up, now=now)
                if result.allowed:
                    follow_up.status = FollowUpStatus.pending
                    follow_up.last_block_reason = None
                    event_repository.create(
                        follow_up_id=follow_up.id,
                        event_type=FollowUpEventType.policy_allowed,
                        actor="scheduler",
                        message="Follow-up passed policy checks.",
                        request_id=generate_request_id(),
                        details=result.details,
                    )
                    event_repository.create(
                        follow_up_id=follow_up.id,
                        event_type=FollowUpEventType.queued,
                        actor="scheduler",
                        message="Follow-up moved to pending delivery queue.",
                        request_id=generate_request_id(),
                        details={"status": FollowUpStatus.pending.value},
                    )
                    log_event(
                        logger,
                        logging.INFO,
                        "follow-up queued",
                        event_type="followup_queued",
                        follow_up_id=follow_up.id,
                        user_id=follow_up.user_id,
                    )
                else:
                    follow_up.status = FollowUpStatus.blocked
                    follow_up.last_block_reason = result.reason
                    event_repository.create(
                        follow_up_id=follow_up.id,
                        event_type=FollowUpEventType.policy_blocked,
                        actor="scheduler",
                        message="Follow-up blocked by policy.",
                        request_id=generate_request_id(),
                        details={"reason": result.reason.value if result.reason else None, **(result.details or {})},
                    )
                    log_event(
                        logger,
                        logging.INFO,
                        "follow-up blocked",
                        event_type="followup_blocked",
                        follow_up_id=follow_up.id,
                        user_id=follow_up.user_id,
                        reason=result.reason.value if result.reason else None,
                    )
                updated += 1

            db.commit()
        return updated

    def run_forever(self, interval_seconds: int) -> None:
        while True:
            updated = self.run_once()
            log_event(logger, logging.INFO, "scheduler tick complete", event_type="scheduler_tick", updated=updated)
            time.sleep(interval_seconds)


class NotificationService:
    def run_once(self) -> int:
        now = datetime.now(timezone.utc)
        sent = 0
        set_worker_name("notifier")
        set_request_id(generate_request_id())
        with SessionLocal() as db:
            follow_up_repository = FollowUpRepository(db)
            event_repository = FollowUpEventRepository(db)
            pending_follow_ups = follow_up_repository.get_pending()
            for follow_up in pending_follow_ups:
                log_event(
                    logger,
                    logging.INFO,
                    "outbound follow-up emitted",
                    event_type="followup_outbound",
                    user_id=follow_up.user_id,
                    follow_up_id=follow_up.id,
                    message_preview=follow_up.outbound_message,
                )
                follow_up.status = FollowUpStatus.sent
                follow_up.sent_at = now
                event_repository.create(
                    follow_up_id=follow_up.id,
                    event_type=FollowUpEventType.sent,
                    actor="notifier",
                    message="Outbound follow-up logged instead of delivered.",
                    request_id=generate_request_id(),
                    details={"sent_at": now.isoformat(), "outbound_message": follow_up.outbound_message},
                )
                sent += 1
            db.commit()
        return sent

    def run_forever(self, interval_seconds: int) -> None:
        while True:
            sent = self.run_once()
            log_event(logger, logging.INFO, "notification tick complete", event_type="notification_tick", sent=sent)
            time.sleep(interval_seconds)
