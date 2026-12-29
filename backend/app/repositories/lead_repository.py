import uuid
from typing import Literal

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.company import Company
from app.models.lead import Lead
from app.models.lead_score import LeadScore
from app.models.outreach_draft import OutreachDraft
from app.models.research_report import ResearchReport


class LeadRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, lead_id: uuid.UUID) -> Lead | None:
        stmt = (
            select(Lead)
            .where(Lead.id == lead_id)
            .options(selectinload(Lead.company), selectinload(Lead.scores))
        )
        return self.db.scalar(stmt)

    def get_by_normalized_email(self, normalized_email: str) -> Lead | None:
        stmt = select(Lead).where(Lead.normalized_email == normalized_email)
        return self.db.scalar(stmt)

    def create(self, lead: Lead) -> Lead:
        self.db.add(lead)
        self.db.flush()
        return lead

    def update(self, lead: Lead, values: dict[str, object]) -> Lead:
        for field, value in values.items():
            setattr(lead, field, value)
        self.db.flush()
        return lead

    def count_related(self, lead_id: uuid.UUID) -> tuple[int, int]:
        research_count = int(
            self.db.scalar(
                select(func.count(ResearchReport.id)).where(ResearchReport.lead_id == lead_id)
            )
            or 0
        )
        outreach_count = int(
            self.db.scalar(
                select(func.count(OutreachDraft.id)).where(OutreachDraft.lead_id == lead_id)
            )
            or 0
        )
        return research_count, outreach_count

    def list_leads(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: str | None = None,
        industry: str | None = None,
        source: str | None = None,
        company_id: uuid.UUID | None = None,
        min_score: int | None = None,
        include_archived: bool = False,
        sort_by: Literal[
            "created_at", "updated_at", "first_name", "status", "score"
        ] = "created_at",
        sort_dir: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[Lead], int]:
        latest_score_sq = (
            select(
                LeadScore.lead_id.label("lead_id"),
                LeadScore.score.label("score"),
            )
            .where(LeadScore.is_latest.is_(True))
            .subquery()
        )

        stmt = (
            select(Lead)
            .outerjoin(Company, Lead.company_id == Company.id)
            .outerjoin(latest_score_sq, Lead.id == latest_score_sq.c.lead_id)
            .options(selectinload(Lead.company), selectinload(Lead.scores))
        )
        count_stmt = (
            select(func.count(Lead.id))
            .outerjoin(Company, Lead.company_id == Company.id)
            .outerjoin(latest_score_sq, Lead.id == latest_score_sq.c.lead_id)
        )

        filters = []
        if not include_archived:
            filters.append(Lead.is_archived.is_(False))
        if status:
            filters.append(Lead.status == status)
        if source:
            filters.append(func.lower(Lead.source) == source.strip().lower())
        if company_id:
            filters.append(Lead.company_id == company_id)
        if industry:
            filters.append(func.lower(Company.industry) == industry.strip().lower())
        if min_score is not None:
            filters.append(latest_score_sq.c.score >= min_score)
        if search:
            pattern = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Lead.first_name).like(pattern),
                    func.lower(Lead.last_name).like(pattern),
                    func.lower(Lead.normalized_email).like(pattern),
                    func.lower(Lead.job_title).like(pattern),
                    func.lower(Company.name).like(pattern),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        sort_column_map = {
            "created_at": Lead.created_at,
            "updated_at": Lead.updated_at,
            "first_name": Lead.first_name,
            "status": Lead.status,
            "score": latest_score_sq.c.score,
        }
        col = sort_column_map[sort_by]
        order_expr = asc(col) if sort_dir == "asc" else desc(col)
        if sort_by == "score":
            order_expr = order_expr.nullslast()

        total = int(self.db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        items = list(
            self.db.scalars(
                stmt.order_by(order_expr, Lead.created_at.desc()).offset(offset).limit(page_size)
            ).all()
        )
        return items, total
