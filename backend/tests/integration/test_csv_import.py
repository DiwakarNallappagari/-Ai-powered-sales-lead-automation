from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.lead import Lead
from app.models.workflow_execution import WorkflowExecution
from app.utils.csv_import import MAX_CSV_BYTES


def test_csv_import_valid_rows_and_workflow_tracking(
    client: TestClient, db_session: Session
) -> None:
    csv_content = (
        b"email,first_name,last_name,job_title,company_name,"
        b"company_industry,company_employee_count\n"
        b"clara@finbridge.example,Clara,Hoffmann,VP Risk,FinBridge,FinTech,130\n"
        b"marcus@finbridge.example,Marcus,Lind,CTO,FinBridge,FinTech,130\n"
    )

    res = client.post(
        "/api/v1/leads/import",
        files={"file": ("leads.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_rows"] == 2
    assert body["imported_count"] == 2
    assert body["duplicate_count"] == 0
    assert body["error_count"] == 0
    assert len(body["imported_lead_ids"]) == 2

    leads = list(db_session.scalars(select(Lead)).all())
    assert len(leads) == 2
    assert leads[0].company_id == leads[1].company_id

    exec_row = db_session.scalar(
        select(WorkflowExecution).where(WorkflowExecution.workflow_name == "csv_lead_import")
    )
    assert exec_row is not None
    assert exec_row.status == "succeeded"
    assert exec_row.payload_summary["imported_count"] == 2

    audit = db_session.scalar(select(AuditLog).where(AuditLog.action == "leads.csv_imported"))
    assert audit is not None


def test_csv_import_reports_duplicates_and_row_errors_without_dropping(
    client: TestClient,
) -> None:
    # Seed existing DB record to test duplicate_in_database
    seed_res = client.post(
        "/api/v1/leads",
        json={"email": "existing@dbco.example", "first_name": "Existing", "company_name": "DBCo"},
    )
    assert seed_res.status_code == 201

    csv_content = (
        "\ufeffWork Email,Full Name,Job Title,Company,Employees\n"
        "fresh@newco.example,Alex Rivera,CISO,NewCo,95\n"
        "FRESH@NEWCO.EXAMPLE,Alex Dup,CISO,NewCo,95\n"
        "existing@dbco.example,Existing Dup,CTO,DBCo,50\n"
        "bad-email,No Email,CTO,BrokenCo,20\n"
        "noname@void.example,,Head of Sec,VoidCo,40\n"
        "badcount@count.example,Count Person,VP,CountCo,notanumber\n"
    ).encode()

    res = client.post(
        "/api/v1/leads/import",
        files={"file": ("mixed.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_rows"] == 6
    assert body["imported_count"] == 1
    assert body["duplicate_count"] == 2
    assert body["error_count"] == 5

    codes_by_row = {err["row_number"]: err["code"] for err in body["errors"]}
    assert codes_by_row == {
        3: "duplicate_in_file",
        4: "duplicate_in_database",
        5: "validation_error",
        6: "validation_error",
        7: "validation_error",
    }


def test_csv_import_rejects_missing_columns_empty_and_invalid_encoding(
    client: TestClient,
) -> None:
    missing = client.post(
        "/api/v1/leads/import",
        files={"file": ("bad_headers.csv", b"first_name,company\nAlice,Acme\n", "text/csv")},
    )
    assert missing.status_code == 400
    assert missing.json()["error"]["code"] == "missing_required_columns"

    empty = client.post(
        "/api/v1/leads/import",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert empty.status_code == 400

    bad_utf8 = client.post(
        "/api/v1/leads/import",
        files={"file": ("latin.csv", b"\xff\xfe\x00\x00", "text/csv")},
    )
    assert bad_utf8.status_code == 400
    assert bad_utf8.json()["error"]["code"] == "invalid_encoding"

    too_big = client.post(
        "/api/v1/leads/import",
        files={"file": ("huge.csv", b"a" * (MAX_CSV_BYTES + 1), "text/csv")},
    )
    assert too_big.status_code == 413


def test_csv_import_detects_potential_duplicates_by_company_and_name(
    client: TestClient,
) -> None:
    client.post(
        "/api/v1/leads",
        json={
            "email": "anna.w@sameco.example",
            "first_name": "Anna",
            "last_name": "Weber",
            "company_name": "SameCo",
        },
    )
    client.post(
        "/api/v1/leads",
        json={
            "email": "a.weber@sameco.example",
            "first_name": "anna",
            "last_name": "weber",
            "company_name": "SameCo",
        },
    )
    client.post(
        "/api/v1/leads",
        json={
            "email": "unique@other.example",
            "first_name": "Max",
            "last_name": "Unique",
            "company_name": "OtherCo",
        },
    )

    res = client.get("/api/v1/leads/duplicates")
    assert res.status_code == 200
    body = res.json()
    assert body["total_groups"] == 1
    assert set(body["groups"][0]["emails"]) == {"anna.w@sameco.example", "a.weber@sameco.example"}
