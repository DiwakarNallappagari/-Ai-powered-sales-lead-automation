import logging
import uuid
from collections import defaultdict
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ConflictError
from app.models.enums import TriggerType, WorkflowStatus
from app.models.lead import Lead
from app.models.workflow_execution import WorkflowExecution
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.import_result import (
    CSVImportSummary,
    CSVRowError,
    DuplicateGroup,
    DuplicateReport,
)
from app.schemas.lead import LeadCreate
from app.services.lead_service import LeadService
from app.utils.csv_import import map_row_to_lead_payload, parse_csv_bytes
from app.utils.normalization import normalize_email

logger = logging.getLogger(__name__)


class CSVImportService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.lead_service = LeadService(db)
        self.audit_repo = AuditLogRepository(db)

    def import_leads_csv(self, *, filename: str, content: bytes) -> CSVImportSummary:
        started_at = datetime.now(UTC)
        execution = WorkflowExecution(
            workflow_name="csv_lead_import",
            trigger_type=str(TriggerType.CSV_IMPORT),
            status=str(WorkflowStatus.RUNNING),
            attempt_count=1,
            max_attempts=1,
            started_at=started_at,
            payload_summary={"filename": filename},
        )
        self.db.add(execution)
        self.db.flush()

        try:
            _headers, rows = parse_csv_bytes(content)
        except Exception as exc:
            execution.status = str(WorkflowStatus.FAILED)
            execution.error_message = str(exc)
            execution.finished_at = datetime.now(UTC)
            self.db.commit()
            raise

        seen_emails: set[str] = set()
        imported_ids: list[uuid.UUID] = []
        errors: list[CSVRowError] = []
        duplicate_count = 0

        for line_number, raw_row in rows:
            raw_email = raw_row.get("email") or None
            safe_raw = {k: v for k, v in raw_row.items() if k != "__extra_columns__"}

            try:
                mapped = map_row_to_lead_payload(raw_row)
                lead_in = LeadCreate.model_validate(mapped)
            except ValidationError as exc:
                reason = "; ".join(
                    f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                    for err in exc.errors()
                )
                errors.append(
                    CSVRowError(
                        row_number=line_number,
                        email=raw_email,
                        code="validation_error",
                        reason=reason,
                        raw_data=safe_raw,
                    )
                )
                continue
            except ValueError as exc:
                code = (
                    "invalid_csv_columns"
                    if "__extra_columns__" in raw_row
                    else "validation_error"
                )
                errors.append(
                    CSVRowError(
                        row_number=line_number,
                        email=raw_email,
                        code=code,
                        reason=str(exc),
                        raw_data=safe_raw,
                    )
                )
                continue

            norm_email = normalize_email(lead_in.email)
            if norm_email in seen_emails:
                duplicate_count += 1
                errors.append(
                    CSVRowError(
                        row_number=line_number,
                        email=lead_in.email,
                        code="duplicate_in_file",
                        reason=f"Duplicate email '{norm_email}' appears earlier in this CSV",
                        raw_data=safe_raw,
                    )
                )
                continue
            seen_emails.add(norm_email)

            # Isolate each row in a savepoint so invalid/duplicate rows do not rollback valid ones.
            savepoint = self.db.begin_nested()
            try:
                created = self.lead_service.create_lead(lead_in, commit=False)
                savepoint.commit()
                imported_ids.append(created.id)
            except ConflictError as exc:
                savepoint.rollback()
                duplicate_count += 1
                errors.append(
                    CSVRowError(
                        row_number=line_number,
                        email=lead_in.email,
                        code="duplicate_in_database",
                        reason=exc.message,
                        raw_data=safe_raw,
                    )
                )
            except Exception:
                savepoint.rollback()
                logger.exception(
                    "Unexpected database error importing CSV row",
                    extra={"row_number": line_number, "workflow_execution_id": str(execution.id)},
                )
                errors.append(
                    CSVRowError(
                        row_number=line_number,
                        email=lead_in.email,
                        code="database_error",
                        reason="Failed to persist lead row due to a database error",
                        raw_data=safe_raw,
                    )
                )

        finished_at = datetime.now(UTC)
        summary_data = {
            "filename": filename,
            "total_rows": len(rows),
            "imported_count": len(imported_ids),
            "duplicate_count": duplicate_count,
            "error_count": len(errors),
        }
        execution.status = str(WorkflowStatus.SUCCEEDED)
        execution.finished_at = finished_at
        execution.payload_summary = summary_data

        self.audit_repo.record(
            action="leads.csv_imported",
            entity_type="workflow_execution",
            entity_id=str(execution.id),
            changes=summary_data,
        )
        self.db.commit()

        enrichment_execution_ids: list[uuid.UUID] = []
        enrichment_skipped_count = 0
        enrichment_skipped_reason = None
        if self.settings.AUTO_ENRICH_ON_IMPORT:
            company_ids = list(
                dict.fromkeys(
                    company_id
                    for company_id in self.db.scalars(
                        select(Lead.company_id).where(
                            Lead.id.in_(imported_ids),
                            Lead.company_id.is_not(None),
                        )
                    ).all()
                    if company_id is not None
                )
            )
            if not self.settings.ai_configured:
                enrichment_skipped_count = len(company_ids)
                enrichment_skipped_reason = (
                    "Claude is not configured; no external research was performed."
                )
            else:
                max_companies = max(0, self.settings.AUTO_ENRICH_MAX_COMPANIES_PER_IMPORT)
                for company_id in company_ids[:max_companies]:
                    execution = WorkflowExecution(
                        workflow_name="company_enrichment",
                        trigger_type=str(TriggerType.CSV_IMPORT),
                        status=str(WorkflowStatus.PENDING),
                        attempt_count=0,
                        max_attempts=3,
                        payload_summary={"company_id": str(company_id)},
                    )
                    self.db.add(execution)
                    self.db.flush()
                    enrichment_execution_ids.append(execution.id)
                enrichment_skipped_count = max(0, len(company_ids) - len(enrichment_execution_ids))
                if enrichment_skipped_count:
                    enrichment_skipped_reason = (
                        "Per-import enrichment limit reached; remaining companies were not queued."
                    )
                self.db.commit()

        return CSVImportSummary(
            workflow_execution_id=execution.id,
            filename=filename,
            total_rows=len(rows),
            imported_count=len(imported_ids),
            duplicate_count=duplicate_count,
            error_count=len(errors),
            imported_lead_ids=imported_ids,
            enrichment_execution_ids=enrichment_execution_ids,
            enrichment_skipped_count=enrichment_skipped_count,
            enrichment_skipped_reason=enrichment_skipped_reason,
            errors=errors,
        )

    def detect_potential_duplicates(self) -> DuplicateReport:
        """Identify active leads sharing same company + full name (case-insensitive)."""
        leads = list(
            self.db.scalars(
                select(Lead)
                .where(Lead.is_archived.is_(False))
                .order_by(Lead.created_at.asc())
            ).all()
        )
        buckets: dict[str, list[Lead]] = defaultdict(list)
        for lead in leads:
            if not lead.company_id:
                continue
            first = lead.first_name.strip().lower()
            last = lead.last_name.strip().lower()
            full_name = f"{first} {last}".strip()
            if not full_name:
                continue
            key = f"{lead.company_id}:{full_name}"
            buckets[key].append(lead)

        groups = [
            DuplicateGroup(
                reason="same_company_and_name",
                key=key,
                lead_ids=[lead.id for lead in matched],
                emails=[lead.normalized_email for lead in matched],
            )
            for key, matched in buckets.items()
            if len(matched) > 1
        ]
        return DuplicateReport(total_groups=len(groups), groups=groups)
