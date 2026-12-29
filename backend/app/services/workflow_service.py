import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, NotFoundError
from app.models.enums import WorkflowStatus
from app.models.workflow_execution import WorkflowExecution
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.common import PaginatedResponse
from app.schemas.scoring import ScoringCriteria
from app.schemas.workflow import WorkflowExecutionRead
from app.services.company_enrichment_service import CompanyEnrichmentService
from app.services.scoring_service import ScoringService

logger = logging.getLogger(__name__)


class WorkflowService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = WorkflowRepository(db)

    def list_executions(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> PaginatedResponse[WorkflowExecutionRead]:
        items, total = self.repository.list_executions(
            page=page,
            page_size=page_size,
            status=status,
        )
        return PaginatedResponse.create(
            items=[WorkflowExecutionRead.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def get_execution(self, execution_id: uuid.UUID) -> WorkflowExecutionRead:
        execution = self.repository.get_by_id(execution_id)
        if not execution:
            raise NotFoundError(f"Workflow execution '{execution_id}' not found")
        return WorkflowExecutionRead.model_validate(execution)

    def retry_execution(self, execution_id: uuid.UUID) -> WorkflowExecutionRead:
        execution = self.repository.get_by_id(execution_id)
        if not execution:
            raise NotFoundError(f"Workflow execution '{execution_id}' not found")
        if execution.status != str(WorkflowStatus.FAILED):
            raise AppException(
                "Only failed workflow executions can be retried",
                code="workflow_not_retryable",
                status_code=409,
            )
        if execution.attempt_count >= execution.max_attempts:
            raise AppException(
                "Workflow retry limit reached",
                code="workflow_retry_limit_reached",
                status_code=409,
            )
        if execution.workflow_name == "company_enrichment":
            try:
                return CompanyEnrichmentService(self.db).process(execution_id)
            except Exception as exc:
                raise AppException(
                    "Company enrichment retry failed; inspect execution history",
                    code="company_enrichment_retry_failed",
                    status_code=500,
                ) from exc
        if execution.workflow_name != "lead_scoring_batch":
            raise AppException(
                "The original input for this workflow is not retained; start a new run instead",
                code="workflow_input_not_retained",
                status_code=409,
            )
        lead_ids = execution.payload_summary.get("lead_ids")
        if not isinstance(lead_ids, list) or not lead_ids:
            raise AppException(
                "This workflow does not have retryable input data",
                code="workflow_input_not_retained",
                status_code=409,
            )

        now = datetime.now(UTC)
        claim = self.db.execute(
            update(WorkflowExecution)
            .where(
                WorkflowExecution.id == execution_id,
                WorkflowExecution.status == str(WorkflowStatus.FAILED),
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
            raise AppException(
                "Workflow is no longer eligible for retry",
                code="workflow_retry_conflict",
                status_code=409,
            )
        self.db.commit()
        self.db.expire_all()
        execution = self.repository.get_by_id(execution_id)
        if not execution:
            raise NotFoundError(f"Workflow execution '{execution_id}' not found")

        try:
            scorer = ScoringService(self.db)
            criteria_data = execution.payload_summary.get("criteria")
            criteria = (
                ScoringCriteria.model_validate(criteria_data)
                if isinstance(criteria_data, dict)
                else None
            )
            update_status = execution.payload_summary.get("update_status_if_new", True)
            for lead_id in lead_ids:
                scorer.score_lead(
                    uuid.UUID(lead_id),
                    criteria=criteria,
                    update_status_if_new=update_status is not False,
                    commit=False,
                )
            execution.status = str(WorkflowStatus.SUCCEEDED)
            execution.finished_at = datetime.now(UTC)
            execution.payload_summary = {
                **execution.payload_summary,
                "scored_count": len(lead_ids),
            }
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            failed = self.repository.get_by_id(execution_id)
            if failed:
                failed.status = str(WorkflowStatus.FAILED)
                failed.error_message = f"Retry failed ({type(exc).__name__})"
                failed.finished_at = datetime.now(UTC)
                self.db.commit()
            logger.exception(
                "Workflow retry failed",
                extra={"workflow_execution_id": str(execution_id)},
            )
            raise AppException(
                "Workflow retry failed; inspect the execution history for status",
                code="workflow_retry_failed",
                status_code=500,
            ) from exc

        self.db.refresh(execution)
        return WorkflowExecutionRead.model_validate(execution)
