from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.config import settings


logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt_template(filename: str) -> str:
    return (PROMPTS_DIR / filename).read_text(encoding="utf-8").strip()


class FollowUpExtractionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    should_create: bool = Field(description="Whether a follow-up should be scheduled.")
    topic: str | None = Field(default=None, min_length=3, max_length=160)
    reason: str | None = Field(default=None, min_length=5, max_length=500)
    due_at: datetime | None = None
    proposed_message: str | None = Field(default=None, min_length=5, max_length=500)

    @field_validator("due_at")
    @classmethod
    def validate_timezone_awareness(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("due_at must be timezone-aware")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_required_fields(self) -> "FollowUpExtractionPayload":
        if self.should_create:
            if not all([self.topic, self.reason, self.due_at, self.proposed_message]):
                raise ValueError("topic, reason, due_at, and proposed_message are required when should_create is true")
        return self


@dataclass
class FollowUpCandidate:
    topic: str
    reason: str
    due_at: datetime
    proposed_message: str


class LLMFollowUpExtractor:
    def __init__(self, client: OpenAI | None = None) -> None:
        self.client = client
        self.system_prompt = load_prompt_template("followup_extractor_system.txt")
        self.user_prompt = load_prompt_template("followup_extractor_user.txt")

    def extract(
        self,
        message: str,
        *,
        now: datetime | None = None,
        user_timezone: str = "UTC",
    ) -> FollowUpCandidate | None:
        current_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        normalized = message.strip()
        if not normalized:
            return None

        if self.client is None:
            try:
                self.client = OpenAI(timeout=settings.openai_timeout_seconds)
            except Exception:
                logger.exception("failed to initialize OpenAI client")
                return None

        try:
            response = self.client.responses.create(
                model=settings.followup_llm_model,
                input=[
                    {"role": "system", "content": self.system_prompt},
                    {
                        "role": "user",
                        "content": self.user_prompt.format(
                            now_iso=current_time.isoformat(),
                            user_timezone=user_timezone,
                            message=normalized,
                        ),
                    },
                ],
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "follow_up_extraction",
                        "strict": True,
                        "schema": self._schema(),
                    }
                },
            )
        except Exception:
            logger.exception("llm follow-up extraction request failed")
            return None

        payload = self._parse_response(response=response, now=current_time)
        if payload is None or not payload.should_create:
            return None

        return FollowUpCandidate(
            topic=payload.topic,
            reason=payload.reason,
            due_at=payload.due_at,
            proposed_message=payload.proposed_message,
        )

    def _parse_response(self, *, response: Any, now: datetime) -> FollowUpExtractionPayload | None:
        refusal = getattr(response, "refusal", None)
        if refusal:
            logger.warning("llm extraction refused request")
            return None

        output_text = getattr(response, "output_text", None)
        if not output_text:
            logger.warning("llm extraction returned empty output")
            return None

        try:
            raw_payload = json.loads(output_text)
        except json.JSONDecodeError:
            logger.warning("llm extraction returned invalid json")
            return None

        try:
            payload = FollowUpExtractionPayload.model_validate(raw_payload)
        except ValidationError:
            logger.warning("llm extraction failed schema validation")
            return None

        if not payload.should_create:
            return payload

        if payload.due_at <= now + timedelta(seconds=30):
            logger.warning("llm extraction due_at was too soon")
            return None

        if payload.due_at > now + timedelta(days=30):
            logger.warning("llm extraction due_at exceeded allowed planning horizon")
            return None

        return payload

    @staticmethod
    def _schema() -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "should_create": {"type": "boolean"},
                "topic": {"type": ["string", "null"]},
                "reason": {"type": ["string", "null"]},
                "due_at": {"type": ["string", "null"], "format": "date-time"},
                "proposed_message": {"type": ["string", "null"]},
            },
            "required": ["should_create", "topic", "reason", "due_at", "proposed_message"],
            "additionalProperties": False,
        }
