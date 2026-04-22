import json
from datetime import datetime, timedelta, timezone

from app.services.followup_extractor import LLMFollowUpExtractor


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.output_text = json.dumps(payload)
        self.refusal = None


class FakeResponsesClient:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def create(self, **kwargs):  # noqa: ANN003
        return FakeResponse(self.payload)


class FakeOpenAIClient:
    def __init__(self, payload: dict) -> None:
        self.responses = FakeResponsesClient(payload)


def test_extractor_returns_candidate_for_valid_structured_output() -> None:
    now = datetime(2026, 4, 22, 12, 0, tzinfo=timezone.utc)
    extractor = LLMFollowUpExtractor(
        client=FakeOpenAIClient(
            {
                "should_create": True,
                "topic": "Proposal review",
                "reason": "The user explicitly asked to be reminded tomorrow.",
                "due_at": (now + timedelta(hours=4)).isoformat(),
                "proposed_message": "Checking in on your proposal review. Want help wrapping it up?",
            }
        )
    )

    result = extractor.extract("Please remind me tomorrow to review the proposal.", now=now, user_timezone="UTC")

    assert result is not None
    assert result.topic == "Proposal review"


def test_extractor_rejects_invalid_structured_output() -> None:
    now = datetime(2026, 4, 22, 12, 0, tzinfo=timezone.utc)
    extractor = LLMFollowUpExtractor(
        client=FakeOpenAIClient(
            {
                "should_create": True,
                "topic": "Bad output",
                "reason": "This payload is invalid because due_at is too soon.",
                "due_at": (now + timedelta(seconds=10)).isoformat(),
                "proposed_message": "Checking in too early.",
            }
        )
    )

    result = extractor.extract("Remind me soon.", now=now, user_timezone="UTC")

    assert result is None
