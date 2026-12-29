import uuid
from typing import Any, Literal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.company import Company
from app.models.lead import Lead
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.company_repository import CompanyRepository
from app.repositories.lead_repository import LeadRepository
from app.schemas.common import PaginatedResponse
from app.schemas.company import CompanySummary
from app.schemas.lead import (
    LeadCreate,
    LeadDetail,
    LeadRead,
    LeadScoreRead,
    LeadScoreSummary,
    LeadUpdate,
)
from app.utils.normalization import (
    extract_company_domain_from_email,
    normalize_domain,
    normalize_email,
)


def _pick_latest_score(lead: Lead):
    for score in lead.scores:
        if score.is_latest:
            return score
    return lead.scores[0] if lead.scores else None


def serialize_lead(lead: Lead) -> LeadRead:
    latest = _pick_latest_score(lead)
    return LeadRead(
        id=lead.id,
        company_id=lead.company_id,
        email=lead.email,
        normalized_email=lead.normalized_email,
        first_name=lead.first_name,
        last_name=lead.last_name,
        job_title=lead.job_title,
        phone=lead.phone,
        source=lead.source,
        status=lead.status,
        is_archived=lead.is_archived,
        last_contacted_at=lead.last_contacted_at,
        next_followup_at=lead.next_followup_at,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
        company=CompanySummary.model_validate(lead.company) if lead.company else None,
        latest_score=LeadScoreSummary.model_validate(latest) if latest else None,
    )


class LeadService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.lead_repo = LeadRepository(db)
        self.company_repo = CompanyRepository(db)
        self.audit_repo = AuditLogRepository(db)

    def _resolve_or_create_company(self, payload: LeadCreate) -> Company | None:
        if payload.company_id is not None:
            company = self.company_repo.get_by_id(payload.company_id)
            if not company:
                raise NotFoundError(f"Company '{payload.company_id}' not found")
            return company

        domain = normalize_domain(payload.company_domain or payload.company_website)
        if not domain:
            domain = extract_company_domain_from_email(payload.email)

        if domain:
            existing = self.company_repo.get_by_domain(domain)
            if existing:
                return existing

        if payload.company_name:
            existing_by_name = self.company_repo.get_by_name_ci(payload.company_name)
            if existing_by_name:
                return existing_by_name

            company = Company(
                name=payload.company_name,
                normalized_domain=domain,
                industry=payload.company_industry,
                employee_range=payload.company_employee_range,
                employee_count=payload.company_employee_count,
                country=payload.company_country,
                website=payload.company_website,
                description=payload.company_description,
            )
            return self.company_repo.create(company)

        return None

    def create_lead(self, payload: LeadCreate, *, commit: bool = True) -> LeadRead:
        norm_email = normalize_email(payload.email)
        existing = self.lead_repo.get_by_normalized_email(norm_email)
        if existing:
            raise ConflictError(
                f"Lead with email '{norm_email}' already exists",
                details={"existing_lead_id": str(existing.id)},
            )

        company = self._resolve_or_create_company(payload)
        lead = Lead(
            company_id=company.id if company else None,
            email=payload.email.strip(),
            normalized_email=norm_email,
            first_name=payload.first_name,
            last_name=payload.last_name,
            job_title=payload.job_title,
            phone=payload.phone,
            source=payload.source,
            status=str(payload.status),
            next_followup_at=payload.next_followup_at,
        )

        try:
            self.lead_repo.create(lead)
            self.audit_repo.record(
                action="lead.created",
                entity_type="lead",
                entity_id=str(lead.id),
                changes={
                    "normalized_email": lead.normalized_email,
                    "source": lead.source,
                    "company_id": str(lead.company_id) if lead.company_id else None,
                },
            )
            if commit:
                self.db.commit()
        except IntegrityError as exc:
            if commit:
                self.db.rollback()
            raise ConflictError(f"Lead with email '{norm_email}' already exists") from exc

        loaded = self.lead_repo.get_by_id(lead.id)
        return serialize_lead(loaded or lead)

    def get_lead(self, lead_id: uuid.UUID) -> LeadDetail:
        lead = self.lead_repo.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        latest = _pick_latest_score(lead)
        research_count, outreach_count = self.lead_repo.count_related(lead.id)
        base = serialize_lead(lead)
        return LeadDetail(
            **base.model_dump(),
            latest_score_detail=LeadScoreRead.model_validate(latest) if latest else None,
            research_count=research_count,
            outreach_count=outreach_count,
        )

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
    ) -> PaginatedResponse[LeadRead]:
        items, total = self.lead_repo.list_leads(
            page=page,
            page_size=page_size,
            search=search,
            status=status,
            industry=industry,
            source=source,
            company_id=company_id,
            min_score=min_score,
            include_archived=include_archived,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
        return PaginatedResponse.create(
            items=[serialize_lead(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
        )

    def update_lead(self, lead_id: uuid.UUID, payload: LeadUpdate) -> LeadRead:
        lead = self.lead_repo.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")

        updates: dict[str, Any] = payload.model_dump(exclude_unset=True)
        if "status" in updates and updates["status"] is not None:
            updates["status"] = str(updates["status"])

        if "email" in updates and updates["email"] is not None:
            norm_email = normalize_email(updates["email"])
            if norm_email != lead.normalized_email:
                existing = self.lead_repo.get_by_normalized_email(norm_email)
                if existing and existing.id != lead.id:
                    raise ConflictError(f"Lead with email '{norm_email}' already exists")
            updates["normalized_email"] = norm_email

        if "company_id" in updates and updates["company_id"] is not None:
            company = self.company_repo.get_by_id(updates["company_id"])
            if not company:
                raise NotFoundError(f"Company '{updates['company_id']}' not found")

        if updates:
            changed_fields = sorted(updates.keys())
            try:
                self.lead_repo.update(lead, updates)
                self.audit_repo.record(
                    action="lead.updated",
                    entity_type="lead",
                    entity_id=str(lead.id),
                    changes={"fields": changed_fields},
                )
                self.db.commit()
            except IntegrityError as exc:
                self.db.rollback()
                raise ConflictError("Update conflicts with an existing lead record") from exc

        loaded = self.lead_repo.get_by_id(lead.id)
        return serialize_lead(loaded or lead)

    def set_archived(self, lead_id: uuid.UUID, *, archived: bool) -> LeadRead:
        lead = self.lead_repo.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")

        if lead.is_archived != archived:
            self.lead_repo.update(lead, {"is_archived": archived})
            self.audit_repo.record(
                action="lead.archived" if archived else "lead.restored",
                entity_type="lead",
                entity_id=str(lead.id),
                changes={"is_archived": archived},
            )
            self.db.commit()

        loaded = self.lead_repo.get_by_id(lead.id)
        return serialize_lead(loaded or lead)
