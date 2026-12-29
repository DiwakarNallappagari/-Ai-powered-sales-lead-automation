import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppException, NotFoundError
from app.models.enums import LeadScoreCategory, LeadStatus, TriggerType, WorkflowStatus
from app.models.lead import Lead
from app.models.lead_score import LeadScore
from app.models.workflow_execution import WorkflowExecution
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.lead_repository import LeadRepository
from app.repositories.lead_score_repository import LeadScoreRepository
from app.schemas.scoring import (
    BulkScoreResponse,
    LeadScoreResponse,
    ScoringCriteria,
)
from app.services.scoring_engine import evaluate_lead

logger = logging.getLogger(__name__)


class ScoringService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.lead_repo = LeadRepository(db)
        self.score_repo = LeadScoreRepository(db)
        self.audit_repo = AuditLogRepository(db)

    def score_lead(
        self,
        lead_id: uuid.UUID,
        *,
        criteria: ScoringCriteria | None = None,
        update_status_if_new: bool = True,
        commit: bool = True,
    ) -> LeadScoreResponse:
        lead = self.lead_repo.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")

        result = evaluate_lead(lead, lead.company, criteria)
        self.score_repo.clear_latest(lead.id)

        score_record = LeadScore(
            lead_id=lead.id,
            score=result.score,
            category=str(result.category),
            ruleset_version=result.ruleset_version,
            factor_breakdown=[f.model_dump() for f in result.factor_breakdown],
            missing_fields=result.missing_fields,
            recommended_action=result.recommended_action,
            is_latest=True,
        )
        self.score_repo.create(score_record)

        if (
            update_status_if_new
            and lead.status == str(LeadStatus.NEW)
            and result.category
            in {LeadScoreCategory.HIGH_PRIORITY, LeadScoreCategory.QUALIFIED}
        ):
            lead.status = str(LeadStatus.QUALIFIED)

        self.audit_repo.record(
            action="lead.scored",
            entity_type="lead",
            entity_id=str(lead.id),
            changes={
                "score": result.score,
                "category": str(result.category),
                "ruleset_version": result.ruleset_version,
            },
        )
        if commit:
            self.db.commit()
            self.db.refresh(score_record)
        return LeadScoreResponse.model_validate(score_record)

    def get_score_history(self, lead_id: uuid.UUID) -> list[LeadScoreResponse]:
        lead = self.lead_repo.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        records = self.score_repo.list_for_lead(lead_id)
        return [LeadScoreResponse.model_validate(r) for r in records]

    def bulk_score_leads(
        self,
        *,
        lead_ids: list[uuid.UUID] | None = None,
        criteria: ScoringCriteria | None = None,
        update_status_if_new: bool = True,
    ) -> BulkScoreResponse:
        started_at = datetime.now(UTC)
        execution = WorkflowExecution(
            workflow_name="lead_scoring_batch",
            trigger_type=str(TriggerType.MANUAL),
            status=str(WorkflowStatus.RUNNING),
            attempt_count=1,
            max_attempts=3,
            started_at=started_at,
        )
        self.db.add(execution)
        self.db.flush()

        stmt = select(Lead).where(Lead.is_archived.is_(False)).options(selectinload(Lead.company))
        if lead_ids is not None:
            stmt = stmt.where(Lead.id.in_(lead_ids))
        targets = list(self.db.scalars(stmt).all())
        execution.payload_summary = {
            "requested_count": len(lead_ids) if lead_ids is not None else "all_active",
            "lead_ids": [str(lead.id) for lead in targets],
            "criteria": criteria.model_dump() if criteria else None,
            "update_status_if_new": update_status_if_new,
        }

        scored: list[LeadScoreResponse] = []
        try:
            for lead in targets:
                res = self.score_lead(
                    lead.id,
                    criteria=criteria,
                    update_status_if_new=update_status_if_new,
                    commit=False,
                )
                scored.append(res)

            execution.status = str(WorkflowStatus.SUCCEEDED)
            execution.finished_at = datetime.now(UTC)
            execution.payload_summary = {
                **execution.payload_summary,
                "scored_count": len(scored),
            }
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            failed = self.db.get(WorkflowExecution, execution.id)
            if failed:
                failed.status = str(WorkflowStatus.FAILED)
                failed.error_message = f"Execution failed ({type(exc).__name__})"
                failed.finished_at = datetime.now(UTC)
                self.db.commit()
            logger.exception(
                "Lead scoring batch failed",
                extra={"workflow_execution_id": str(execution.id)},
            )
            if isinstance(exc, SQLAlchemyError):
                raise AppException(
                    "Lead scoring failed because of a database error",
                    code="scoring_database_error",
                    status_code=503,
                ) from exc
            raise

        return BulkScoreResponse(
            workflow_execution_id=execution.id,
            scored_count=len(scored),
            scores=scored,
        )
