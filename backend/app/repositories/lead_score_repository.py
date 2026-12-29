import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.lead_score import LeadScore


class LeadScoreRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def clear_latest(self, lead_id: uuid.UUID) -> None:
        stmt = (
            update(LeadScore)
            .where(LeadScore.lead_id == lead_id, LeadScore.is_latest.is_(True))
            .values(is_latest=False)
        )
        self.db.execute(stmt)

    def create(self, score_record: LeadScore) -> LeadScore:
        self.db.add(score_record)
        self.db.flush()
        return score_record

    def list_for_lead(self, lead_id: uuid.UUID) -> list[LeadScore]:
        stmt = (
            select(LeadScore)
            .where(LeadScore.lead_id == lead_id)
            .order_by(LeadScore.created_at.desc())
        )
        return list(self.db.scalars(stmt).all())
