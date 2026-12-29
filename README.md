# AI-Powered Sales Lead Automation System

A production-minded B2B GTM automation platform built with **FastAPI**, **PostgreSQL**, optional **Anthropic Claude API**, and **React + TypeScript + Tailwind CSS**.

> **Current Status:** Lead management, CSV import, explainable scoring, AI research/outreach, analytics, workflow history/retries, and signed lead webhooks are implemented. The dashboard reads live API data and refreshes periodically. Claude requests require an API key; without one, the app labels its local fallback rather than pretending it performed external research. Scheduled recurring jobs are not wired up yet.

## Architecture

See [docs/architecture.md](docs/architecture.md) for the system architecture diagram, layer responsibilities, database schema design, API surface, automation workflows, and staged delivery plan.

## Planned Execution Stages

1. **Stage 1:** Architecture and repository structure *(complete)*
2. **Stage 2:** FastAPI setup, configuration, and database connection *(complete)*
3. **Stage 3:** Database models, migrations, and lead APIs *(complete)*
4. **Stage 4:** CSV import, validation, and deduplication *(complete)*
5. **Stage 5:** Lead scoring engine *(implemented)*
6. **Stage 6:** Claude AI integration *(implemented; optional key with explicit local fallback)*
7. **Stage 7:** Webhooks and workflow execution history *(implemented; recurring scheduler remains future work)*
8. **Stage 8:** Logging, monitoring, and tests *(core coverage implemented)*
9. **Stage 9:** React dashboard *(implemented; polls the API every 30 seconds)*
10. **Stage 10:** Docker, CI/CD, deployment, and documentation *(deployment automation remains future work)*

## Safety & Data Policy

- Uses synthetic seed data and permitted public APIs only; no unauthorized scraping.
- Never automatically sends sales emails—outreach drafts require human review and approval.
- Never commits `.env` files or API secrets.

## Frontend Development

The frontend requires Node.js and npm. Start the FastAPI backend on `http://127.0.0.1:8000`, then open a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite proxies `/api` and `/health` to the local backend at `http://127.0.0.1:8000`. Set `VITE_API_BASE_URL` when the API is hosted elsewhere.

The dashboard uses database-backed analytics, workflow runs, audit activity, and lead records; it does not invent meetings, revenue, or other unsupported metrics. Lead management includes search, status/archive filters, pagination, CSV row-level errors, scoring, and follow-up dates. The lead detail workspace supports company research and editable outreach drafts. Draft approval does not send email.

To create a production build, run:

```powershell
cd frontend
npm run build
```

## Backend Setup

Use Python 3.11 or newer. Copy `.env.example` to `.env`, configure a PostgreSQL database, then from the repository root run:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API health check is `GET /health`; interactive API documentation is available at `http://127.0.0.1:8000/docs`. Backend tests use `python -m pytest` from `backend`; use `ruff check app tests` for linting.

## Configuration and Integrations

Important `.env` settings:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL SQLAlchemy URL; use a local SQLite URL only for development/testing |
| `ANTHROPIC_API_KEY` | Optional Claude credential; never expose it to Vite or the browser |
| `ANTHROPIC_MODEL` | Configurable Claude model name |
| `ANTHROPIC_TIMEOUT_SECONDS`, `ANTHROPIC_MAX_RETRIES` | Bound AI request time and retries |
| `WEBHOOK_SECRET` | Shared secret for signed lead-event requests; replace the sample value |
| `CORS_ORIGINS` | Comma-separated trusted frontend origins |
| `SCHEDULER_ENABLED` | Reserved configuration; recurring jobs are not currently started by the app |

Claude-generated output is validated before persistence. When no key is configured or a request fails, the UI identifies the fallback. Company research is based on saved lead context and does not scrape websites. Outreach drafts remain editable and require human review; no email is sent.

## API Highlights

- `POST /api/v1/leads`, `GET /api/v1/leads`, `GET/PATCH /api/v1/leads/{lead_id}`
- `POST /api/v1/leads/import` for CSV import and row-level validation results
- `POST /api/v1/leads/{lead_id}/score` and batch scoring
- `POST /api/v1/leads/{lead_id}/research`
- `POST /api/v1/leads/{lead_id}/generate-outreach`
- `PATCH /api/v1/outreach-drafts/{draft_id}` to edit or approve a draft
- `GET /api/v1/analytics/overview`, `GET /api/v1/workflows`
- `POST /api/v1/workflows/{execution_id}/retry` for eligible failed scoring batches
- `POST /api/v1/webhooks/lead-events` for authenticated `lead.created` events

Webhooks require `X-Webhook-Signature: sha256=<hex HMAC-SHA256 of the exact request body>`. Repeated event IDs with the same payload are idempotent; changed payloads are rejected. Failed events can be retried by resending the same signed event up to the configured attempt limit. Failed CSV imports must be uploaded again because source file contents are not retained.

## Samples and Limitations

- Synthetic CSV examples are in [`data/samples`](data/samples).
- See [`docs/architecture.md`](docs/architecture.md) for architecture, module boundaries, and schema details.
- A Claude API key is needed for live model output; tests mock the external API.
- Analytics are based on recorded app data. Empty databases correctly show empty/zero activity.
- The frontend refreshes by polling, not by WebSocket push.
- APScheduler recurring jobs, email delivery, production container orchestration, and deployment workflows are not currently implemented.
