import hashlib
import hmac
import json

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.lead import Lead
from app.models.webhook_event import WebhookEvent
from app.models.workflow_execution import WorkflowExecution

WEBHOOK_SECRET = "dev-only-webhook-secret-change-me"


def _signed_payload() -> tuple[bytes, str]:
    raw = json.dumps(
        {
            "event_id": "evt_test_20261229_01",
            "event_type": "lead.created",
            "source": "integration-test",
            "data": {
                "email": "webhook@northstar.example",
                "first_name": "Robin",
                "last_name": "Singh",
                "company_name": "Northstar Security",
                "company_industry": "Cybersecurity",
            },
        },
        separators=(",", ":"),
    ).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return raw, f"sha256={signature}"


def test_signed_webhook_is_idempotent(client: TestClient, db_session: Session) -> None:
    raw, signature = _signed_payload()
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Signature": signature,
    }

    first = client.post("/api/v1/webhooks/lead-events", content=raw, headers=headers)
    assert first.status_code == 202
    assert first.json()["status"] == "processed"
    assert first.json()["duplicate"] is False

    repeated = client.post("/api/v1/webhooks/lead-events", content=raw, headers=headers)
    assert repeated.status_code == 202
    assert repeated.json()["status"] == "processed"
    assert repeated.json()["duplicate"] is True
    assert db_session.scalar(select(func.count(Lead.id))) == 1
    assert db_session.scalar(select(func.count(WebhookEvent.id))) == 1
    assert db_session.scalar(select(func.count(WorkflowExecution.id))) == 1


def test_webhook_rejects_reused_event_id_with_different_payload(client: TestClient) -> None:
    raw, signature = _signed_payload()
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Signature": signature,
    }
    response = client.post(
        "/api/v1/webhooks/lead-events",
        content=raw,
        headers=headers,
    )
    assert response.status_code == 202

    changed = json.loads(raw)
    changed["data"]["first_name"] = "Changed"
    changed_raw = json.dumps(changed, separators=(",", ":")).encode()
    changed_signature = hmac.new(
        WEBHOOK_SECRET.encode(),
        changed_raw,
        hashlib.sha256,
    ).hexdigest()
    response = client.post(
        "/api/v1/webhooks/lead-events",
        content=changed_raw,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Signature": f"sha256={changed_signature}",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_webhook_rejects_bad_signature_without_storing_event(
    client: TestClient,
    db_session: Session,
) -> None:
    raw, _ = _signed_payload()
    response = client.post(
        "/api/v1/webhooks/lead-events",
        content=raw,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": "0" * 64},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_signature"
    assert db_session.scalar(select(func.count(WebhookEvent.id))) == 0


def test_webhook_records_processing_conflict(client: TestClient, db_session: Session) -> None:
    client.post(
        "/api/v1/leads",
        json={"email": "webhook@northstar.example", "first_name": "Existing"},
    )
    raw, signature = _signed_payload()
    response = client.post(
        "/api/v1/webhooks/lead-events",
        content=raw,
        headers={"Content-Type": "application/json", "X-Webhook-Signature": signature},
    )

    assert response.status_code == 409
    event = db_session.scalar(
        select(WebhookEvent).where(WebhookEvent.event_id == "evt_test_20261229_01")
    )
    assert event is not None
    assert event.status == "failed"
    assert event.retry_count == 1
    execution = db_session.scalar(
        select(WorkflowExecution).where(WorkflowExecution.webhook_event_id == event.id)
    )
    assert execution is not None
    assert execution.status == "failed"
