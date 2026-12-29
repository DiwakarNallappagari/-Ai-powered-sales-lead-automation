import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import JSONType, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import OutreachStatus

if TYPE_CHECKING:
    from app.models.lead import Lead
    from app.models.user import User


class OutreachDraft(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "outreach_drafts"

    lead_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("leads.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    tone: Mapped[str] = mapped_column(String(50), default="consultative", nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), default=OutreachStatus.DRAFT, index=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    context_used: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lead: Mapped["Lead"] = relationship(back_populates="outreach_drafts")
    approved_by_user: Mapped["User | None"] = relationship(back_populates="approved_drafts")
