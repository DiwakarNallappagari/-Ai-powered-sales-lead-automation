import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.company import Company


class CompanyRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, company_id: uuid.UUID) -> Company | None:
        return self.db.get(Company, company_id)

    def get_by_domain(self, normalized_domain: str) -> Company | None:
        stmt = select(Company).where(Company.normalized_domain == normalized_domain)
        return self.db.scalar(stmt)

    def get_by_name_ci(self, name: str) -> Company | None:
        stmt = select(Company).where(func.lower(Company.name) == name.strip().lower())
        return self.db.scalar(stmt)

    def create(self, company: Company) -> Company:
        self.db.add(company)
        self.db.flush()
        return company

    def update(self, company: Company, values: dict[str, object]) -> Company:
        for field, value in values.items():
            setattr(company, field, value)
        self.db.flush()
        return company

    def list_companies(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        industry: str | None = None,
    ) -> tuple[list[Company], int]:
        stmt = select(Company)
        count_stmt = select(func.count(Company.id))

        filters = []
        if search:
            pattern = f"%{search.strip().lower()}%"
            filters.append(
                or_(
                    func.lower(Company.name).like(pattern),
                    func.lower(Company.normalized_domain).like(pattern),
                )
            )
        if industry:
            filters.append(func.lower(Company.industry) == industry.strip().lower())

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(self.db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        items = list(
            self.db.scalars(
                stmt.order_by(Company.created_at.desc()).offset(offset).limit(page_size)
            ).all()
        )
        return items, total
