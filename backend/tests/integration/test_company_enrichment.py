import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.company import Company
from app.models.research_report import ResearchReport
from app.models.workflow_execution import WorkflowExecution
from app.services.company_enrichment_service import CompanyEnrichmentService
from app.services.csv_import_service import CSVImportService


def test_import_queues_enrichment_with_a_per_import_company_cap(db_session: Session) -> None:
    settings = Settings(
        ANTHROPIC_API_KEY="configured-test-key",
        AUTO_ENRICH_ON_IMPORT=True,
        AUTO_ENRICH_MAX_COMPANIES_PER_IMPORT=1,
    )
    summary = CSVImportService(db_session, settings).import_leads_csv(
        filename="companies.csv",
        content=(
            b"email,first_name,last_name,company_name,company_domain\n"
            b"one@alpha.example,One,Person,Alpha,alpha.example\n"
            b"two@beta.example,Two,Person,Beta,beta.example\n"
        ),
    )

    assert len(summary.enrichment_execution_ids) == 1
    assert summary.enrichment_skipped_count == 1
    execution = db_session.get(WorkflowExecution, summary.enrichment_execution_ids[0])
    assert execution is not None
    assert execution.workflow_name == "company_enrichment"
    assert execution.status == "pending"


def test_enrichment_without_citations_is_recorded_and_does_not_change_company(
    client,
    db_session: Session,
) -> None:
    created = client.post(
        "/api/v1/leads",
        json={
            "email": "research@unknown.example",
            "first_name": "Research",
            "company_name": "Unknown Systems",
        },
    )
    assert created.status_code == 201
    company_id = created.json()["company"]["id"]
    execution = CompanyEnrichmentService(db_session).queue(uuid.UUID(company_id))

    failed = CompanyEnrichmentService(db_session).process(execution.id)

    company_uuid = uuid.UUID(company_id)
    company = db_session.get(Company, company_uuid)
    report = db_session.scalar(
        select(ResearchReport).where(ResearchReport.company_id == company_uuid)
    )
    assert failed.status == "failed"
    assert "no cited public sources" in (failed.error_message or "").lower()
    assert company is not None
    assert company.industry is None
    assert company.employee_range is None
    assert report is not None
    assert report.status == "fallback"
