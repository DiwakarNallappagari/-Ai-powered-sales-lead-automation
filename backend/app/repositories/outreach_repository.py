import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.outreach_draft import OutreachDraft


class OutreachRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, draft: OutreachDraft) -> OutreachDraft:
        self.db.add(draft)
        self.db.flush()
        return draft

    def get_by_id(self, draft_id: uuid.UUID) -> OutreachDraft | None:
        return self.db.scalar(select(OutreachDraft).where(OutreachDraft.id == draft_id))

    def list_for_lead(self, lead_id: uuid.UUID) -> list[OutreachDraft]:
        return list(
            self.db.scalars(
                select(OutreachDraft)
                .where(OutreachDraft.lead_id == lead_id)
                .order_by(OutreachDraft.created_at.desc())
            ).all()
        )
