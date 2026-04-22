from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Conversation, FollowUp, FollowUpEvent, FollowUpEventType, UserProfile


def test_admin_events_endpoint_returns_follow_up_events(client: TestClient, db_session: Session) -> None:
    user = UserProfile(user_id="admin-user", opt_in=True, timezone="UTC")
    db_session.add(user)
    db_session.flush()

    conversation = Conversation(user_id=user.id, user_message="hello", ai_reply="reply")
    db_session.add(conversation)
    db_session.flush()

    follow_up = FollowUp(
        conversation_id=conversation.id,
        user_id=user.id,
        topic="Admin topic",
        reason="Admin event test",
        outbound_message="Message",
        scheduled_for=datetime.now(timezone.utc),
    )
    db_session.add(follow_up)
    db_session.flush()

    db_session.add(
        FollowUpEvent(
            follow_up_id=follow_up.id,
            event_type=FollowUpEventType.created,
            actor="api",
            message="Created event",
            request_id="req-1",
        )
    )
    db_session.commit()

    response = client.get("/admin/follow-up-events")

    assert response.status_code == 200
    payload = response.json()
    assert payload["events"]
    assert payload["events"][0]["event_type"] == "created"
