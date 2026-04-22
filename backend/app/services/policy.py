from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import settings
from app.models import FollowUp, FollowUpBlockReason, UserProfile
from app.repositories import FollowUpRepository


@dataclass
class PolicyResult:
    allowed: bool
    reason: FollowUpBlockReason | None = None
    details: dict | None = None


class FollowUpPolicyService:
    def __init__(self, repository: FollowUpRepository) -> None:
        self.repository = repository

    def evaluate(self, *, user: UserProfile, follow_up: FollowUp, now: datetime) -> PolicyResult:
        if not user.opt_in:
            return PolicyResult(
                allowed=False,
                reason=FollowUpBlockReason.opt_in_required,
                details={"policy": "opt_in_required", "opt_in": user.opt_in},
            )

        try:
            user_tz = ZoneInfo(user.timezone)
        except Exception:
            user_tz = ZoneInfo("UTC")

        local_hour = now.astimezone(user_tz).hour
        start = settings.quiet_hours_start
        end = settings.quiet_hours_end
        in_quiet_hours = local_hour >= start or local_hour < end
        if in_quiet_hours:
            return PolicyResult(
                allowed=False,
                reason=FollowUpBlockReason.quiet_hours,
                details={"policy": "quiet_hours", "local_hour": local_hour, "window_start": start, "window_end": end},
            )

        sent_count = self.repository.count_sent_since(
            user_id=follow_up.user_id,
            since=self.repository.week_window_start(now),
        )
        if sent_count >= settings.max_followups_per_week:
            return PolicyResult(
                allowed=False,
                reason=FollowUpBlockReason.weekly_limit,
                details={"policy": "weekly_limit", "sent_count": sent_count, "max_allowed": settings.max_followups_per_week},
            )

        return PolicyResult(
            allowed=True,
            details={"policy": "allowed", "local_hour": local_hour, "sent_count_last_7_days": sent_count},
        )
