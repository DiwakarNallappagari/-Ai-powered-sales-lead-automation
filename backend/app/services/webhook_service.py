import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ConflictError
from app.models.enums import TriggerType, WebhookEventStatus, WorkflowStatus
from app.models.webhook_event import WebhookEvent
from app.models.workflow_execution import WorkflowExecution
from app.repositories.webhook_repository import WebhookRepository
from app.schemas.webhook import LeadCreatedWebhook, WebhookResult
from app.services.lead_service import LeadService

MAX_WEBHOOK_ATTEMPTS = 3


class WebhookService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = WebhookRepository(db)

    def process_lead_created(self, payload: LeadCreatedWebhook) -> WebhookResult:
        event = self.repository.get_by_event_id(payload.event_id)
        expected_payload = {"lead": payload.data.model_dump(mode="json")}
        if event and (
            event.event_type != payload.event_type
            or event.source != payload.source
            or event.payload.get("lead") != expected_payload["lead"]
        ):
            raise ConflictError(
                "Webhook event ID was already used with a different payload",
                details={"event_id": payload.event_id},
            )
        if event and event.status == str(WebhookEventStatus.PROCESSED):
            return WebhookResult(
                event_id=event.event_id,
                status=event.status,
                duplicate=True,
                lead_id=_lead_id_from_payload(event.payload),
            )
        if event and event.status == str(WebhookEventStatus.RECEIVED):
            return WebhookResult(
                event_id=event.event_id,
                status=event.status,
                duplicate=True,
            )
        if event and event.retry_count >= MAX_WEBHOOK_ATTEMPTS:
            raise ConflictError(
                "Webhook retry limit reached for this event",
                details={"event_id": event.event_id, "status": event.status},
            )

        if event is None:
            event = WebhookEvent(
                event_id=payload.event_id,
                event_type=payload.event_type,
                source=payload.source,
                signature_valid=True,
                status=str(WebhookEventStatus.RECEIVED),
                retry_count=0,
                payload={"lead": payload.data.model_dump(mode="json")},
            )
            try:
                self.repository.create(event)
                self.db.commit()
            except IntegrityError:
                self.db.rollback()
                existing = self.repository.get_by_event_id(payload.event_id)
                if existing:
                    if (
                        existing.event_type != payload.event_type
                        or existing.source != payload.source
                        or existing.payload.get("lead") != expected_payload["lead"]
                    ):
                        raise ConflictError(
                            "Webhook event ID was already used with a different payload",
                            details={"event_id": payload.event_id},
                        ) from None
                    return WebhookResult(
                        event_id=existing.event_id,
                        status=existing.status,
                        duplicate=True,
                        lead_id=_lead_id_from_payload(existing.payload),
                    )
                raise
        else:
            claim = self.db.execute(
                update(WebhookEvent)
                .where(
                    WebhookEvent.id == event.id,
                    WebhookEvent.status == str(WebhookEventStatus.FAILED),
                    WebhookEvent.retry_count < MAX_WEBHOOK_ATTEMPTS,
                )
                .values(
                    status=str(WebhookEventStatus.RECEIVED),
                    error_message=None,
                )
            )
            if claim.rowcount != 1:
                self.db.rollback()
                raise ConflictError(
                    "Webhook event is already being processed",
                    details={"event_id": event.event_id},
                )
            self.db.commit()
            event = self.repository.get_by_event_id(payload.event_id)
            if not event:
                raise ConflictError(
                    "Webhook event could not be claimed for processing",
                    details={"event_id": payload.event_id},
                )

        execution = self._start_execution(event)
        try:
            lead = LeadService(self.db).create_lead(payload.data, commit=False)
            event.status = str(WebhookEventStatus.PROCESSED)
            event.processed_at = datetime.now(UTC)
            execution.status = str(WorkflowStatus.SUCCEEDED)
            execution.finished_at = datetime.now(UTC)
            execution.payload_summary = {"lead_id": str(lead.id)}
            event.payload = {
                "lead": payload.data.model_dump(mode="json"),
                "lead_id": str(lead.id),
            }
            self.db.commit()
            return WebhookResult(
                event_id=event.event_id,
                status=event.status,
                duplicate=False,
                lead_id=lead.id,
            )
        except AppException as exc:
            self.db.rollback()
            failed_event = self.repository.get_by_event_id(payload.event_id)
            if failed_event:
                failed_event.status = str(WebhookEventStatus.FAILED)
                failed_event.error_message = f"Processing failed ({type(exc).__name__})"
                failed_event.retry_count += 1
                failed_execution = self.db.get(WorkflowExecution, execution.id)
                if failed_execution:
                    failed_execution.status = str(WorkflowStatus.FAILED)
                    failed_execution.error_message = (
                        f"Processing failed ({type(exc).__name__})"
                    )
                    failed_execution.finished_at = datetime.now(UTC)
                self.db.commit()
            raise

    def _start_execution(self, event: WebhookEvent) -> WorkflowExecution:
        now = datetime.now(UTC)
        execution = WorkflowExecution(
            workflow_name="lead_webhook_processing",
            trigger_type=str(TriggerType.WEBHOOK),
            webhook_event_id=event.id,
            status=str(WorkflowStatus.RUNNING),
            attempt_count=event.retry_count + 1,
            max_attempts=MAX_WEBHOOK_ATTEMPTS,
            started_at=now,
            payload_summary={"event_id": event.event_id},
        )
        self.db.add(execution)
        self.db.commit()
        return execution


def _lead_id_from_payload(payload: dict[str, object]) -> uuid.UUID | None:
    lead_id = payload.get("lead_id")
    return uuid.UUID(lead_id) if isinstance(lead_id, str) else None
