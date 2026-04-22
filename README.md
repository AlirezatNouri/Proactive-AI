# Proactive AI Follow-Up MVP

Minimal full-stack MVP for proactive follow-ups with a FastAPI backend, PostgreSQL persistence, React frontend, Docker Compose, a scheduler worker, and a notification worker.

## What it does

- Accepts chat messages via `POST /chat`
- Simulates an AI reply
- Uses an LLM-backed extractor with structured JSON output to create follow-up candidates
- Stores users, conversations, and follow-ups in PostgreSQL
- Runs a scheduler every minute to evaluate due follow-ups
- Runs a notification worker that logs outbound messages instead of sending them
- Enforces opt-in, quiet hours, and a maximum of 3 sent follow-ups per 7-day window
- Emits structured JSON logs from API and worker processes
- Tracks request IDs and follow-up audit events
- Includes an admin page and API endpoint for follow-up events

## Architecture

### Backend

- `app/main.py`: FastAPI app and routes
- `app/models.py`: SQLAlchemy models
- `app/schemas.py`: Pydantic request and response schemas
- `app/services/chat.py`: conversation handling and follow-up creation
- `app/services/followup_extractor.py`: OpenAI-backed follow-up extraction with schema validation
- `app/services/policy.py`: policy enforcement
- `app/services/workers.py`: scheduler and notification worker logic
- `app/prompts/`: prompt templates for the extractor
- `app/observability.py`: structured logging and request context

### Frontend

- Single-page React app that submits chat messages and renders the simulated reply plus follow-up status

## Setup with Docker Compose

1. Make sure Docker Desktop is running.
2. From the project root run:

```bash
docker compose up --build
```

3. Open:

- Frontend: `http://localhost:5173`
- Backend API docs: `http://localhost:8000/docs`

Set `OPENAI_API_KEY` before starting the stack if you want LLM extraction enabled. Without it, the extractor fails closed and no follow-up candidate is created.

## Local backend run

1. Create a virtual environment.
2. Install dependencies:

```bash
cd backend
pip install -r requirements.txt
```

3. Set `DATABASE_URL` for a local PostgreSQL instance if needed.
4. Set `OPENAI_API_KEY` and optionally `FOLLOWUP_LLM_MODEL`.
5. Run the API:

```bash
uvicorn app.main:app --reload
```

6. Run workers in separate terminals:

```bash
python -m app.run_scheduler
python -m app.run_notifier
```

## Local frontend run

```bash
cd frontend
npm install
npm run dev
```

## API example

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"demo-user\",\"message\":\"Please remind me tomorrow to review the proposal.\",\"opt_in\":true,\"timezone\":\"America/Toronto\"}"
```

## Policy behavior

- `opt_in` must be `true`
- quiet hours block sends between `22:00` and `08:00` in the user's timezone
- sent follow-ups are capped at 3 over the trailing 7 days

Blocked follow-ups are marked as `blocked` with a stored reason. Allowed follow-ups are moved to `pending`, then the notifier logs and marks them as `sent`.

## Observability

- API requests get a request ID in the response body and `X-Request-ID` header
- API, scheduler, and notifier emit structured JSON logs
- Policy decisions and follow-up delivery transitions are written to `follow_up_events`
- Admin event history is available in the frontend and at `GET /admin/follow-up-events`

## Tests

From `backend/`:

```bash
pytest
```

The test suite covers:

- follow-up creation from `/chat`
- no follow-up when rules do not match
- blocked sends when opt-in is missing
- successful sending for pending follow-ups
- admin follow-up event listing

## Notes

- This MVP creates database tables on startup with SQLAlchemy metadata instead of migrations.
- Follow-up extraction uses OpenAI Structured Outputs and then validates the returned JSON again with Pydantic before persisting anything.
