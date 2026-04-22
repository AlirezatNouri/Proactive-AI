from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import FollowUp, FollowUpEvent, FollowUpStatus
from app.services.followup_extractor import FollowUpCandidate


class StubExtractor:
    def extract(self, message: str, *, now, user_timezone: str) -> FollowUpCandidate | None:
        return FollowUpCandidate(
            topic="Proposal review",
            reason="The user asked for a reminder to review the proposal tomorrow.",
            due_at=now + timedelta(hours=2),
            proposed_message="Checking in on your proposal review. Do you want help with next steps?",
        )


class NullExtractor:
    def extract(self, message: str, *, now, user_timezone: str) -> FollowUpCandidate | None:
        return None


def test_chat_creates_follow_up_when_llm_extractor_returns_candidate(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.services.chat.LLMFollowUpExtractor", StubExtractor)

    response = client.post(
        "/chat",
        json={
            "user_id": "user-1",
            "message": "Please remind me tomorrow to review the proposal.",
            "opt_in": True,
            "timezone": "UTC",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["follow_up"] is not None
    assert payload["request_id"]
    assert payload["follow_up"]["topic"] == "Proposal review"
    assert payload["follow_up"]["reason"].startswith("The user asked")
    assert payload["follow_up"]["proposed_message"].startswith("Checking in")

    follow_up = db_session.query(FollowUp).one()
    assert follow_up.status == FollowUpStatus.scheduled
    assert follow_up.topic == "Proposal review"
    assert db_session.query(FollowUpEvent).count() == 1


def test_chat_skips_follow_up_when_extractor_returns_none(
    client: TestClient,
    db_session: Session,
    monkeypatch,
) -> None:
    monkeypatch.setattr("app.services.chat.LLMFollowUpExtractor", NullExtractor)
    response = client.post(
        "/chat",
        json={
            "user_id": "user-2",
            "message": "Thanks for the update.",
            "opt_in": True,
            "timezone": "UTC",
        },
    )

    assert response.status_code == 200
    assert response.json()["follow_up"] is None
    assert response.json()["request_id"]
    assert db_session.query(FollowUp).count() == 0
    assert db_session.query(FollowUpEvent).count() == 0
