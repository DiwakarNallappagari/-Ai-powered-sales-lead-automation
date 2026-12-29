import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.company import Company
from app.models.lead import Lead
from scripts.seed_data import seed_database


def test_create_lead_normalizes_email_and_creates_company(
    client: TestClient, db_session: Session
) -> None:
    payload = {
        "email": "  VP.Sec@AcmeCloud.Example ",
        "first_name": "  Elena ",
        "last_name": " Rostova ",
        "job_title": "VP Security",
        "company_name": "Acme Cloud",
        "company_industry": "B2B SaaS",
        "company_website": "https://www.acmecloud.example/about",
    }
    res = client.post("/api/v1/leads", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["normalized_email"] == "vp.sec@acmecloud.example"
    assert data["first_name"] == "Elena"
    assert data["last_name"] == "Rostova"
    assert data["company"]["normalized_domain"] == "acmecloud.example"
    assert data["status"] == "new"

    logs = list(db_session.scalars(select(AuditLog).where(AuditLog.entity_id == data["id"])).all())
    assert len(logs) == 1
    assert logs[0].action == "lead.created"


def test_duplicate_email_returns_409(client: TestClient) -> None:
    first = client.post(
        "/api/v1/leads",
        json={"email": "alex@dup.example", "first_name": "Alex", "company_name": "Dup Corp"},
    )
    assert first.status_code == 201

    dup = client.post(
        "/api/v1/leads",
        json={"email": "ALEX@DUP.EXAMPLE", "first_name": "Alex2"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"


def test_second_lead_reuses_existing_company_by_email_domain(
    client: TestClient, db_session: Session
) -> None:
    r1 = client.post(
        "/api/v1/leads",
        json={
            "email": "one@shared.example",
            "first_name": "One",
            "company_name": "Shared Systems",
            "company_industry": "FinTech",
        },
    )
    r2 = client.post(
        "/api/v1/leads",
        json={"email": "two@shared.example", "first_name": "Two"},
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["company_id"] == r2.json()["company_id"]

    companies = list(
        db_session.scalars(
            select(Company).where(Company.normalized_domain == "shared.example")
        ).all()
    )
    assert len(companies) == 1


def test_update_archive_restore_and_filter_leads(client: TestClient) -> None:
    created = client.post(
        "/api/v1/leads",
        json={
            "email": "lead@filter.example",
            "first_name": "Jordan",
            "last_name": "Lee",
            "job_title": "CISO",
            "company_name": "FilterTech",
            "company_industry": "Cybersecurity",
        },
    ).json()
    lead_id = created["id"]

    updated = client.patch(
        f"/api/v1/leads/{lead_id}",
        json={"status": "qualified", "phone": "+49 30 123456"},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "qualified"
    assert updated.json()["phone"] == "+49 30 123456"

    # Search and filter
    listed = client.get(
        "/api/v1/leads",
        params={"search": "ciso", "status": "qualified", "industry": "cybersecurity"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == lead_id

    # Archive hides from default listing
    archived = client.post(f"/api/v1/leads/{lead_id}/archive")
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True

    default_list = client.get("/api/v1/leads")
    assert default_list.json()["total"] == 0

    with_archived = client.get("/api/v1/leads", params={"include_archived": True})
    assert with_archived.json()["total"] == 1

    # Restore makes it visible again
    restored = client.post(f"/api/v1/leads/{lead_id}/restore")
    assert restored.status_code == 200
    assert restored.json()["is_archived"] is False

    # Detail view includes counts
    detail = client.get(f"/api/v1/leads/{lead_id}")
    assert detail.status_code == 200
    assert detail.json()["research_count"] == 0
    assert detail.json()["outreach_count"] == 0


def test_lead_not_found_and_validation_error(client: TestClient) -> None:
    missing = client.get(f"/api/v1/leads/{uuid.uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"

    invalid = client.post(
        "/api/v1/leads",
        json={"email": "not-an-email", "first_name": "Bad"},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_company_endpoints_and_conflict(client: TestClient) -> None:
    res = client.post(
        "/api/v1/companies",
        json={"name": "Orbit Security", "website": "https://orbitsec.example", "industry": "SaaS"},
    )
    assert res.status_code == 201
    company_id = res.json()["id"]

    dup = client.post(
        "/api/v1/companies",
        json={"name": "Orbit Duplicate", "domain": "www.orbitsec.example"},
    )
    assert dup.status_code == 409

    patched = client.patch(f"/api/v1/companies/{company_id}", json={"employee_count": 120})
    assert patched.status_code == 200
    assert patched.json()["employee_count"] == 120

    listed = client.get("/api/v1/companies", params={"search": "orbit"})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_seed_database_is_idempotent(db_session: Session) -> None:
    first = seed_database(db_session)
    assert first["users_created"] == 1
    assert first["companies_created"] == 8
    assert first["leads_created"] == 12

    second = seed_database(db_session)
    assert second == {"users_created": 0, "companies_created": 0, "leads_created": 0}

    assert len(list(db_session.scalars(select(Lead)).all())) == 12
