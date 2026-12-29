import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.workflow_execution import WorkflowExecution


def test_score_lead_rescore_history_and_status_promotion(
    client: TestClient, db_session: Session
) -> None:
    created = client.post(
        "/api/v1/leads",
        json={
            "email": "ciso@medsecure.example",
            "first_name": "Emma",
            "last_name": "Berg",
            "job_title": "CISO",
            "phone": "+31 20 5550199",
            "source": "inbound_web",
            "company_name": "MedSecure",
            "company_industry": "HealthTech",
            "company_employee_count": 220,
            "company_country": "Netherlands",
            "company_description": "Regulated clinic interoperability platform.",
        },
    ).json()
    lead_id = created["id"]

    score_res = client.post(f"/api/v1/leads/{lead_id}/score")
    assert score_res.status_code == 200
    body = score_res.json()
    assert body["score"] >= 85
    assert body["category"] == "high_priority"
    assert body["is_latest"] is True
    assert "NOT a scientifically validated" in body["methodology_note"]

    # Status auto-promoted from new -> qualified
    lead_after = client.get(f"/api/v1/leads/{lead_id}").json()
    assert lead_after["status"] == "qualified"
    assert lead_after["latest_score"]["score"] == body["score"]

    # Re-score with custom criteria flipping is_latest
    rescore_res = client.post(
        f"/api/v1/leads/{lead_id}/score",
        json={
            "criteria": {
                "ruleset_version": "strict-v2",
                "target_industries": ["manufacturing"],
                "target_employee_min": 500,
                "target_employee_max": 2000,
            }
        },
    )
    assert rescore_res.status_code == 200
    assert rescore_res.json()["ruleset_version"] == "strict-v2"
    assert rescore_res.json()["score"] < body["score"]

    history = client.get(f"/api/v1/leads/{lead_id}/scores")
    assert history.status_code == 200
    items = history.json()
    assert len(items) == 2
    assert sum(1 for item in items if item["is_latest"]) == 1

    audit_entries = list(
        db_session.scalars(
            select(AuditLog).where(AuditLog.action == "lead.scored", AuditLog.entity_id == lead_id)
        ).all()
    )
    assert len(audit_entries) == 2


def test_batch_scoring_and_filter_sort_by_score(client: TestClient, db_session: Session) -> None:
    high_lead = client.post(
        "/api/v1/leads",
        json={
            "email": "cto@highfit.example",
            "first_name": "High",
            "job_title": "CTO",
            "source": "inbound_web",
            "company_name": "HighFit SaaS",
            "company_industry": "B2B SaaS",
            "company_employee_count": 100,
            "company_country": "Germany",
            "company_description": "Enterprise SaaS workflow engine.",
        },
    ).json()
    low_lead = client.post(
        "/api/v1/leads",
        json={
            "email": "intern@lowfit.example",
            "first_name": "Low",
            "job_title": "Office Assistant",
            "source": "manual",
            "company_name": "LowFit Retail",
            "company_industry": "Retail",
            "company_employee_count": 4,
        },
    ).json()

    batch = client.post("/api/v1/leads/score-batch")
    assert batch.status_code == 200
    assert batch.json()["scored_count"] == 2

    exec_row = db_session.scalar(
        select(WorkflowExecution).where(WorkflowExecution.workflow_name == "lead_scoring_batch")
    )
    assert exec_row is not None
    assert exec_row.status == "succeeded"

    sorted_res = client.get(
        "/api/v1/leads", params={"sort_by": "score", "sort_dir": "desc"}
    ).json()
    assert sorted_res["items"][0]["id"] == high_lead["id"]
    assert sorted_res["items"][1]["id"] == low_lead["id"]

    filtered = client.get("/api/v1/leads", params={"min_score": 70}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == high_lead["id"]


def test_scoring_criteria_endpoint_and_404(client: TestClient) -> None:
    res = client.get("/api/v1/scoring/criteria")
    assert res.status_code == 200
    body = res.json()
    assert body["thresholds"]["high_priority"] == "80-100"
    assert "NOT a scientifically validated" in body["methodology_note"]

    missing = client.post(f"/api/v1/leads/{uuid.uuid4()}/score")
    assert missing.status_code == 404
