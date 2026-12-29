import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.company import Company
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.company_repository import CompanyRepository
from app.schemas.common import PaginatedResponse
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate
from app.utils.normalization import normalize_domain


class CompanyService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.company_repo = CompanyRepository(db)
        self.audit_repo = AuditLogRepository(db)

    def create_company(self, payload: CompanyCreate) -> CompanyRead:
        normalized_dom = normalize_domain(payload.domain or payload.website)
        if normalized_dom and self.company_repo.get_by_domain(normalized_dom):
            raise ConflictError(f"Company with domain '{normalized_dom}' already exists")

        company = Company(
            name=payload.name,
            normalized_domain=normalized_dom,
            industry=payload.industry,
            employee_range=payload.employee_range,
            employee_count=payload.employee_count,
            country=payload.country,
            website=payload.website,
            description=payload.description,
            metadata_json=payload.metadata_json,
        )
        try:
            self.company_repo.create(company)
            self.audit_repo.record(
                action="company.created",
                entity_type="company",
                entity_id=str(company.id),
                changes={"name": company.name, "normalized_domain": company.normalized_domain},
            )
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError(
                "Company could not be created due to a uniqueness conflict"
            ) from exc

        self.db.refresh(company)
        return CompanyRead.model_validate(company)

    def get_company(self, company_id: uuid.UUID) -> CompanyRead:
        company = self.company_repo.get_by_id(company_id)
        if not company:
            raise NotFoundError(f"Company '{company_id}' not found")
        return CompanyRead.model_validate(company)

    def update_company(self, company_id: uuid.UUID, payload: CompanyUpdate) -> CompanyRead:
        company = self.company_repo.get_by_id(company_id)
        if not company:
            raise NotFoundError(f"Company '{company_id}' not found")

        updates = payload.model_dump(exclude_unset=True)
        if "website" in updates and updates["website"]:
            new_domain = normalize_domain(updates["website"])
            if new_domain and new_domain != company.normalized_domain:
                existing = self.company_repo.get_by_domain(new_domain)
                if existing and existing.id != company.id:
                    raise ConflictError(f"Domain '{new_domain}' is already assigned")
                updates["normalized_domain"] = new_domain

        if updates:
            self.company_repo.update(company, updates)
            self.audit_repo.record(
                action="company.updated",
                entity_type="company",
                entity_id=str(company.id),
                changes={"fields": sorted(updates.keys())},
            )
            self.db.commit()
            self.db.refresh(company)
        return CompanyRead.model_validate(company)

    def list_companies(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        industry: str | None = None,
    ) -> PaginatedResponse[CompanyRead]:
        items, total = self.company_repo.list_companies(
            page=page,
            page_size=page_size,
            search=search,
            industry=industry,
        )
        return PaginatedResponse.create(
            items=[CompanyRead.model_validate(c) for c in items],
            total=total,
            page=page,
            page_size=page_size,
        )
