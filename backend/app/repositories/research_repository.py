import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.research_report import ResearchReport


class ResearchRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, report: ResearchReport) -> ResearchReport:
        self.db.add(report)
        self.db.flush()
        return report

    def list_for_lead(self, lead_id: uuid.UUID) -> list[ResearchReport]:
        return list(
            self.db.scalars(
                select(ResearchReport)
                .where(ResearchReport.lead_id == lead_id)
                .order_by(ResearchReport.created_at.desc())
            ).all()
        )
