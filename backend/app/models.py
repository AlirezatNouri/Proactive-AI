from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FollowUpStatus(str, Enum):
    scheduled = "scheduled"
    pending = "pending"
    sent = "sent"
    blocked = "blocked"


class FollowUpBlockReason(str, Enum):
    opt_in_required = "opt_in_required"
    quiet_hours = "quiet_hours"
    weekly_limit = "weekly_limit"


class FollowUpEventType(str, Enum):
    created = "created"
    policy_allowed = "policy_allowed"
    policy_blocked = "policy_blocked"
    queued = "queued"
    sent = "sent"
    admin_viewed = "admin_viewed"


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    conversations: Mapped[list[Conversation]] = relationship(back_populates="user")


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_profiles.id"), nullable=False)
    user_message: Mapped[str] = mapped_column(Text, nullable=False)
    ai_reply: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped[UserProfile] = relationship(back_populates="conversations")
    follow_ups: Mapped[list[FollowUp]] = relationship(back_populates="conversation")


class FollowUp(Base):
    __tablename__ = "follow_ups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_profiles.id"), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[FollowUpStatus] = mapped_column(
        SqlEnum(FollowUpStatus),
        default=FollowUpStatus.scheduled,
        nullable=False,
        index=True,
    )
    outbound_message: Mapped[str] = mapped_column(Text, nullable=False)
    last_block_reason: Mapped[FollowUpBlockReason | None] = mapped_column(SqlEnum(FollowUpBlockReason), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    conversation: Mapped[Conversation] = relationship(back_populates="follow_ups")
    events: Mapped[list[FollowUpEvent]] = relationship(back_populates="follow_up")


class FollowUpEvent(Base):
    __tablename__ = "follow_up_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    follow_up_id: Mapped[int] = mapped_column(ForeignKey("follow_ups.id"), nullable=False, index=True)
    event_type: Mapped[FollowUpEventType] = mapped_column(SqlEnum(FollowUpEventType), nullable=False, index=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    details_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    follow_up: Mapped[FollowUp] = relationship(back_populates="events")
