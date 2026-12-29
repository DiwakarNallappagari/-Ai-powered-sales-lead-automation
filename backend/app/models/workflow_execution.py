import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import TriggerType, WorkflowStatus

if TYPE_CHECKING:
    from app.models.lead import Lead
    from app.models.webhook_event import WebhookEvent


class WorkflowExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workflow_executions"

    workflow_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    trigger_type: Mapped[str] = mapped_column(
        String(40), default=TriggerType.MANUAL, nullable=False
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(180), unique=True, index=True, nullable=True
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("leads.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    webhook_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("webhook_events.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(40), default=WorkflowStatus.PENDING, index=True, nullable=False
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_summary: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead | None"] = relationship(back_populates="workflow_executions")
    webhook_event: Mapped["WebhookEvent | None"] = relationship(
        back_populates="workflow_executions"
    )
