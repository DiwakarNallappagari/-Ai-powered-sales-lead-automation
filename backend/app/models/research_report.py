import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ResearchStatus

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.lead import Lead


class ResearchReport(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "research_reports"

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("leads.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    provider: Mapped[str] = mapped_column(String(50), default="anthropic", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), default=ResearchStatus.COMPLETED, index=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    business_needs: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    product_opportunities: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    evidence_notes: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    uncertainties: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    raw_metadata: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="research_reports")
    lead: Mapped["Lead | None"] = relationship(back_populates="research_reports")
