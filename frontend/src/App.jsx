import { useEffect, useState } from "react";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export default function App() {
  const [message, setMessage] = useState("");
  const [userId, setUserId] = useState("demo-user");
  const [timezone, setTimezone] = useState("America/Toronto");
  const [optIn, setOptIn] = useState(true);
  const [response, setResponse] = useState(null);
  const [requestId, setRequestId] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [events, setEvents] = useState([]);
  const [eventsLoading, setEventsLoading] = useState(false);

  async function loadEvents() {
    setEventsLoading(true);
    try {
      const result = await fetch(`${apiBaseUrl}/admin/follow-up-events`);

      if (!result.ok) {
        throw new Error(`Events request failed with status ${result.status}`);
      }

      const payload = await result.json();
      setEvents(payload.events);
    } catch (eventsError) {
      setError(eventsError.message);
    } finally {
      setEventsLoading(false);
    }
  }

  useEffect(() => {
    void loadEvents();
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");

    try {
      const result = await fetch(`${apiBaseUrl}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, message, opt_in: optIn, timezone }),
      });

      if (!result.ok) {
        throw new Error(`Request failed with status ${result.status}`);
      }

      const payload = await result.json();
      setResponse(payload);
      setRequestId(payload.request_id);
      setMessage("");
      void loadEvents();
    } catch (submissionError) {
      setError(submissionError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="page">
      <section className="panel">
        <div className="eyebrow">Proactive AI Follow-Up</div>
        <h1>MVP chat and follow-up console</h1>
        <p className="lede">
          Submit a user message, simulate an AI response, and preview whether a follow-up was scheduled.
        </p>

        <form onSubmit={handleSubmit} className="form">
          <label>
            User ID
            <input value={userId} onChange={(event) => setUserId(event.target.value)} required />
          </label>

          <label>
            Timezone
            <input value={timezone} onChange={(event) => setTimezone(event.target.value)} required />
          </label>

          <label className="checkbox">
            <input type="checkbox" checked={optIn} onChange={(event) => setOptIn(event.target.checked)} />
            Opt in to follow-ups
          </label>

          <label>
            Message
            <textarea
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              rows="5"
              placeholder="Example: Please remind me tomorrow to review the proposal."
              required
            />
          </label>

          <button type="submit" disabled={submitting}>
            {submitting ? "Sending..." : "Send message"}
          </button>
        </form>

        {error ? <div className="error">{error}</div> : null}

        {response ? (
          <section className="result">
            <h2>Response</h2>
            <p>{response.ai_reply}</p>
            <div className="meta">Conversation ID: {response.conversation_id}</div>
            <div className="meta">Request ID: {requestId}</div>
            {response.follow_up ? (
              <div className="followup">
                <strong>Scheduled follow-up</strong>
                <div>{response.follow_up.topic}</div>
                <div>{response.follow_up.reason}</div>
                <div>Status: {response.follow_up.status}</div>
                <div>Due: {new Date(response.follow_up.due_at).toLocaleString()}</div>
                <div>Message: {response.follow_up.proposed_message}</div>
              </div>
            ) : (
              <div className="meta">No follow-up candidate detected.</div>
            )}
          </section>
        ) : null}

        <section className="result">
          <div className="admin-header">
            <h2>Admin follow-up events</h2>
            <button type="button" onClick={() => void loadEvents()} disabled={eventsLoading}>
              {eventsLoading ? "Refreshing..." : "Refresh events"}
            </button>
          </div>
          <div className="events-list">
            {events.length ? (
              events.map((event) => (
                <article key={event.id} className="event-card">
                  <div className="event-topline">
                    <strong>{event.event_type}</strong>
                    <span>{new Date(event.created_at).toLocaleString()}</span>
                  </div>
                  <div>Follow-up ID: {event.follow_up_id}</div>
                  <div>Actor: {event.actor}</div>
                  <div>Request ID: {event.request_id ?? "n/a"}</div>
                  <div>{event.message}</div>
                  {event.details_json ? <pre>{event.details_json}</pre> : null}
                </article>
              ))
            ) : (
              <div className="meta">No follow-up events yet.</div>
            )}
          </div>
        </section>
      </section>
    </main>
  );
}
