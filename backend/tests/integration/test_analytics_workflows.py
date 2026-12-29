from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.workflow_execution import WorkflowExecution


def test_analytics_counts_live_leads_scores_followups_and_activity(client: TestClient) -> None:
    followup = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    created = client.post(
        "/api/v1/leads",
        json={
            "email": "maya@northstar.example",
            "first_name": "Maya",
            "last_name": "Chen",
            "job_title": "Security Director",
            "company_name": "Northstar Security",
            "company_industry": "Cybersecurity",
            "next_followup_at": followup,
        },
    )
    assert created.status_code == 201
    lead_id = created.json()["id"]

    scored = client.post(
        "/api/v1/leads/score-batch",
        json={"lead_ids": [lead_id]},
    )
    assert scored.status_code == 200
    assert scored.json()["scored_count"] == 1

    overview = client.get("/api/v1/analytics/overview")
    assert overview.status_code == 200
    data = overview.json()
    assert data["total_leads"] == 1
    assert data["due_followups"] == 1
    assert data["scored_leads"] == 1
    assert data["average_score"] == scored.json()["scores"][0]["score"]
    assert sum(row["count"] for row in data["pipeline"]) == 1
    assert any("Maya Chen" in item["summary"] for item in data["recent_activity"])

    runs = client.get("/api/v1/workflows")
    assert runs.status_code == 200
    assert runs.json()["total"] == 1
    assert runs.json()["items"][0]["workflow_name"] == "lead_scoring_batch"
    assert runs.json()["items"][0]["status"] == "succeeded"
    assert runs.json()["items"][0]["duration_ms"] is not None

    history = client.get("/api/v1/analytics/activity?page=1&page_size=2")
    assert history.status_code == 200
    assert history.json()["total"] >= 2
    assert history.json()["items"][0]["action"] in {"lead.scored", "leads.csv_imported"}


def test_analytics_and_workflows_return_empty_state(client: TestClient) -> None:
    overview = client.get("/api/v1/analytics/overview")
    assert overview.status_code == 200
    assert overview.json()["total_leads"] == 0
    assert overview.json()["average_score"] is None
    assert overview.json()["pipeline"] == []
    assert overview.json()["recent_activity"] == []

    workflows = client.get("/api/v1/workflows")
    assert workflows.status_code == 200
    assert workflows.json()["total"] == 0
    assert workflows.json()["items"] == []
    assert client.get("/api/v1/analytics/activity").json()["total"] == 0


def test_failed_scoring_workflow_can_be_retried(client: TestClient, db_session: Session) -> None:
    created = client.post(
        "/api/v1/leads",
        json={
            "email": "retry@northstar.example",
            "first_name": "Retry",
            "company_name": "Northstar",
        },
    )
    assert created.status_code == 201
    execution = WorkflowExecution(
        workflow_name="lead_scoring_batch",
        trigger_type="manual",
        status="failed",
        attempt_count=1,
        max_attempts=3,
        error_message="Execution failed (RuntimeError)",
        payload_summary={
            "lead_ids": [created.json()["id"]],
            "criteria": None,
            "update_status_if_new": True,
        },
    )
    db_session.add(execution)
    db_session.commit()

    response = client.post(f"/api/v1/workflows/{execution.id}/retry")

    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert response.json()["attempt_count"] == 2
