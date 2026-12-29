import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import LeadStatus

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.lead_score import LeadScore
    from app.models.outreach_draft import OutreachDraft
    from app.models.research_report import ResearchReport
    from app.models.workflow_execution import WorkflowExecution


class Lead(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "leads"

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    job_title: Mapped[str | None] = mapped_column(String(180), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source: Mapped[str] = mapped_column(String(80), default="manual", index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), default=LeadStatus.NEW, index=True, nullable=False
    )
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    last_contacted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_followup_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )

    company: Mapped["Company | None"] = relationship(back_populates="leads")
    scores: Mapped[list["LeadScore"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(LeadScore.created_at)",
    )
    research_reports: Mapped[list["ResearchReport"]] = relationship(
        back_populates="lead",
        passive_deletes=True,
        order_by="desc(ResearchReport.created_at)",
    )
    outreach_drafts: Mapped[list["OutreachDraft"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="desc(OutreachDraft.created_at)",
    )
    workflow_executions: Mapped[list["WorkflowExecution"]] = relationship(
        back_populates="lead",
        passive_deletes=True,
    )
