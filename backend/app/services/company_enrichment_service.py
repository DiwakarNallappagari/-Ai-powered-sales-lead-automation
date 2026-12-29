import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, NotFoundError
from app.models.enums import TriggerType, WorkflowStatus
from app.models.lead import Lead
from app.models.workflow_execution import WorkflowExecution
from app.repositories.company_repository import CompanyRepository
from app.schemas.workflow import WorkflowExecutionRead
from app.services.ai_service import AIService

logger = logging.getLogger(__name__)


class CompanyEnrichmentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.company_repository = CompanyRepository(db)

    def queue(self, company_id: uuid.UUID) -> WorkflowExecutionRead:
        company = self.company_repository.get_by_id(company_id)
        if not company:
            raise NotFoundError(f"Company '{company_id}' not found")

        executions = self.db.scalars(
            select(WorkflowExecution).where(
                WorkflowExecution.workflow_name == "company_enrichment",
                WorkflowExecution.status.in_(
                    [str(WorkflowStatus.PENDING), str(WorkflowStatus.RUNNING)]
                ),
            )
        ).all()
        for execution in executions:
            if execution.payload_summary.get("company_id") == str(company_id):
                return WorkflowExecutionRead.model_validate(execution)

        execution = WorkflowExecution(
            workflow_name="company_enrichment",
            trigger_type=str(TriggerType.MANUAL),
            status=str(WorkflowStatus.PENDING),
            attempt_count=0,
            max_attempts=3,
            payload_summary={"company_id": str(company_id)},
        )
        self.db.add(execution)
        self.db.commit()
        self.db.refresh(execution)
        return WorkflowExecutionRead.model_validate(execution)

    def process(self, execution_id: uuid.UUID) -> WorkflowExecutionRead:
        now = datetime.now(UTC)
        claim = self.db.execute(
            update(WorkflowExecution)
            .where(
                WorkflowExecution.id == execution_id,
                WorkflowExecution.workflow_name == "company_enrichment",
                WorkflowExecution.status.in_(
                    [str(WorkflowStatus.PENDING), str(WorkflowStatus.FAILED)]
                ),
                WorkflowExecution.attempt_count < WorkflowExecution.max_attempts,
            )
            .values(
                status=str(WorkflowStatus.RUNNING),
                attempt_count=WorkflowExecution.attempt_count + 1,
                started_at=now,
                finished_at=None,
                error_message=None,
            )
        )
        if claim.rowcount != 1:
            self.db.rollback()
            execution = self.db.get(WorkflowExecution, execution_id)
            if not execution:
                raise NotFoundError(f"Workflow execution '{execution_id}' not found")
            return WorkflowExecutionRead.model_validate(execution)

        self.db.commit()
        self.db.expire_all()
        execution = self.db.get(WorkflowExecution, execution_id)
        if not execution:
            raise NotFoundError(f"Workflow execution '{execution_id}' not found")

        try:
            company_id = uuid.UUID(execution.payload_summary["company_id"])
            company = self.company_repository.get_by_id(company_id)
            if not company:
                raise NotFoundError(f"Company '{company_id}' not found")
            lead = self.db.scalar(
                select(Lead)
                .where(Lead.company_id == company.id)
                .order_by(Lead.created_at.asc())
                .limit(1)
            )
            if not lead:
                raise AppException(
                    "Company enrichment requires at least one linked lead",
                    code="company_lead_required",
                    status_code=409,
                )

            report = AIService(self.db).research_lead(lead.id)
            if report.status != "completed" or not report.sources:
                raise AppException(
                    "No cited public sources were returned; no company fields were changed",
                    code="enrichment_sources_unavailable",
                    status_code=503,
                )

            fields = {
                "industry": report.industry,
                "employee_range": report.employee_range,
            }
            updates = {
                key: value
                for key, value in fields.items()
                if value and not getattr(company, key)
            }
            if updates:
                self.company_repository.update(company, updates)

            metadata = dict(company.metadata_json)
            metadata["enrichment"] = {
                "business_model": report.business_model,
                "products_services": report.products_services,
                "potential_customer_fit": report.potential_customer_fit,
                "confidence_score": report.confidence_score,
                "sources": [source.model_dump(mode="json") for source in report.sources],
                "unknown_fields": report.unknown_fields,
                "updated_at": datetime.now(UTC).isoformat(),
            }
            self.company_repository.update(company, {"metadata_json": metadata})

            execution.status = str(WorkflowStatus.SUCCEEDED)
            execution.finished_at = datetime.now(UTC)
            execution.payload_summary = {
                **execution.payload_summary,
                "research_report_id": str(report.id),
                "updated_fields": sorted(updates),
                "source_count": len(report.sources),
            }
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            failed = self.db.get(WorkflowExecution, execution_id)
            if failed:
                failed.status = str(WorkflowStatus.FAILED)
                failed.error_message = (
                    exc.message
                    if isinstance(exc, AppException)
                    else f"Enrichment failed ({type(exc).__name__})"
                )
                failed.finished_at = datetime.now(UTC)
                self.db.commit()
            logger.exception(
                "Company enrichment failed",
                extra={"workflow_execution_id": str(execution_id)},
            )
            raise

        self.db.refresh(execution)
        return WorkflowExecutionRead.model_validate(execution)
