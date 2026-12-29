# System Architecture — AI-Powered Sales Lead Automation System

## 1. Architectural Principles

- **Lightweight monolith for 8 GB RAM / Windows 11:** One FastAPI backend process (with in-process APScheduler and background execution tracked in PostgreSQL), one PostgreSQL database, and one React + Vite frontend. No Redis, Celery, Kafka, or unnecessary containers.
- **Strict layered separation:**
  - `api/` — Thin HTTP routers, dependency injection, request/response wiring, webhook signature guards.
  - `core/` — Settings (`pydantic-settings`), structured JSON logging, database engine/session lifecycle, exception handlers, CORS, security/rate-limiting helpers.
  - `models/` — SQLAlchemy 2.x ORM models representing 9 normalized tables with FKs, indexes, unique constraints, and timestamps.
  - `schemas/` — Pydantic v2 DTOs for API input/output, CSV row validation, scoring output, webhook payloads, and structured Claude JSON responses.
  - `repositories/` — Focused database query and persistence methods; zero business rules.
  - `services/` — Core business logic (leads, CSV ingestion, deduplication, explainable scoring, AI research/outreach orchestration, analytics, workflow execution tracking, audit logging).
  - `integrations/` — External service adapters (Anthropic Claude client with timeouts/retries/fallback, HMAC webhook verifier).
  - `workers/` — APScheduler job definitions, overlap guards, retry policies, and workflow handlers.
  - `utils/` — Pure helpers (email/domain normalization, text cleanup, deterministic hashing for deduplication/idempotency).
  - `tests/` — Pytest unit and integration suites with mocked external APIs.
- **Human-in-the-loop AI:** Outreach drafts are generated, stored, edited, and approved by users; emails are never automatically sent.
- **Fail-safe & auditable:** Every webhook event, workflow run, AI call, and lead mutation records status, timestamps, and structured failure metadata without leaking secrets.

## 2. High-Level Diagram

```mermaid
flowchart LR
    UI["React + TS + Tailwind Dashboard"] -->|REST / JSON| API["FastAPI API Layer (/api/v1)"]
    EXT["External GTM / CRM Sources"] -->|Signed Webhook HMAC-SHA256| WH["Webhook Endpoint"]
    WH --> API

    API --> SVC["Services Layer"]
    SCHED["APScheduler Workers"] --> SVC

    SVC --> SCORE["Configurable Lead Scoring Engine"]
    SVC --> CLAUDE["Claude Integration (Retry / Timeout / Fallback)"]
    SVC --> REPO["Repositories Layer"]

    CLAUDE -->|Structured JSON| ANTHROPIC["Anthropic Claude API"]
    REPO --> PG["PostgreSQL (9 Normalized Tables)"]
```

## 3. Database Schema (9 Normalized Tables)

```mermaid
erDiagram
    USERS ||--o{ OUTREACH_DRAFTS : "approves/edits"
    USERS ||--o{ AUDIT_LOGS : "performs"
    COMPANIES ||--o{ LEADS : "employs"
    COMPANIES ||--o{ RESEARCH_REPORTS : "has"
    LEADS ||--o{ LEAD_SCORES : "scored_by"
    LEADS ||--o{ OUTREACH_DRAFTS : "targets"
    LEADS ||--o{ WORKFLOW_EXECUTIONS : "processed_in"
    WEBHOOK_EVENTS ||--o{ WORKFLOW_EXECUTIONS : "triggers"

    USERS {
        uuid id PK
        string email UK
        string full_name
        string role
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }
    COMPANIES {
        uuid id PK
        string name
        string normalized_domain UK
        string industry
        string employee_range
        int employee_count
        string country
        string website
        text description
        jsonb metadata_json
        timestamp created_at
        timestamp updated_at
    }
    LEADS {
        uuid id PK
        uuid company_id FK
        string email
        string normalized_email UK
        string first_name
        string last_name
        string job_title
        string phone
        string source
        string status
        boolean is_archived
        timestamp last_contacted_at
        timestamp next_followup_at
        timestamp created_at
        timestamp updated_at
    }
    LEAD_SCORES {
        uuid id PK
        uuid lead_id FK
        int score
        string category
        string ruleset_version
        jsonb factor_breakdown
        jsonb missing_fields
        text recommended_action
        boolean is_latest
        timestamp created_at
        timestamp updated_at
    }
    RESEARCH_REPORTS {
        uuid id PK
        uuid company_id FK
        uuid lead_id FK
        string provider
        string model_name
        string status
        text summary
        jsonb business_needs
        jsonb product_opportunities
        jsonb evidence_notes
        jsonb uncertainties
        jsonb raw_metadata
        timestamp created_at
        timestamp updated_at
    }
    OUTREACH_DRAFTS {
        uuid id PK
        uuid lead_id FK
        uuid approved_by_user_id FK
        string subject
        text body
        string tone
        string status
        string model_name
        jsonb context_used
        timestamp approved_at
        timestamp created_at
        timestamp updated_at
    }
    WORKFLOW_EXECUTIONS {
        uuid id PK
        string workflow_name
        string trigger_type
        string idempotency_key UK
        uuid lead_id FK
        uuid webhook_event_id FK
        string status
        int attempt_count
        int max_attempts
        text error_message
        jsonb payload_summary
        timestamp started_at
        timestamp finished_at
        timestamp created_at
        timestamp updated_at
    }
    WEBHOOK_EVENTS {
        uuid id PK
        string event_id UK
        string event_type
        string source
        boolean signature_valid
        string status
        int retry_count
        jsonb payload
        text error_message
        timestamp processed_at
        timestamp created_at
        timestamp updated_at
    }
    AUDIT_LOGS {
        uuid id PK
        uuid actor_user_id FK
        string action
        string entity_type
        string entity_id
        jsonb changes
        string request_id
        timestamp created_at
        timestamp updated_at
    }
```

## 4. Key API Endpoints (Planned)

- `GET /health` — Service & DB readiness check.
- `POST /api/v1/leads`, `GET /api/v1/leads`, `GET /api/v1/leads/{lead_id}`, `PATCH /api/v1/leads/{lead_id}`, `POST /api/v1/leads/{lead_id}/archive`
- `POST /api/v1/leads/import` — CSV upload with row-level validation, normalization, deduplication, and detailed error report.
- `POST /api/v1/leads/{lead_id}/score` — Configurable heuristic lead scoring (0–100) with transparent breakdown.
- `POST /api/v1/leads/{lead_id}/research` — Claude AI company research & lead insights with safe fallback.
- `POST /api/v1/leads/{lead_id}/generate-outreach` & `PATCH /api/v1/outreach-drafts/{draft_id}` — Editable draft lifecycle (no auto-send).
- `GET /api/v1/analytics/overview` — Real DB-backed KPIs and pipeline distributions.
- `GET /api/v1/workflows` — Execution history, statuses, retries, and failures.
- `POST /api/v1/webhooks/lead-events` — HMAC-SHA256 verified, idempotent webhook ingestion.

## 5. Automation & Reliability Design

- **Idempotency:**
  - Webhook events enforce uniqueness on `event_id`.
  - Scheduled and triggered workflow runs use deterministic `idempotency_key` values and APScheduler `max_instances=1` + `coalesce=True`.
- **Retries & Timeouts:**
  - Claude API calls use configurable timeout (`ANTHROPIC_TIMEOUT_SECONDS`) and bounded exponential backoff (`ANTHROPIC_MAX_RETRIES`), returning a deterministic fallback summary labeled as fallback when credentials are missing or the upstream API fails.
  - Failed workflow jobs track `attempt_count`, `max_attempts`, and `error_message` inside `workflow_executions`.
- **Observability:**
  - Structured JSON logs with `request_id` / `workflow_execution_id` correlation.
  - Explicit secret redaction so API keys and webhook secrets are never logged or returned.
- **Security:**
  - HMAC-SHA256 constant-time signature comparison (`hmac.compare_digest`).
  - Strict Pydantic input validation and safe HTTP error envelopes (no raw stack traces).
  - Configurable CORS allowlist and lightweight in-memory per-IP rate limiting for write/AI/webhook routes.
