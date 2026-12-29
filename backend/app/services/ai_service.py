import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException, NotFoundError
from app.integrations.claude_client import ClaudeClient, ClaudeUnavailableError
from app.integrations.prompts import build_outreach_prompt, build_research_prompt
from app.models.enums import OutreachStatus, ResearchStatus
from app.models.outreach_draft import OutreachDraft
from app.models.research_report import ResearchReport
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.lead_repository import LeadRepository
from app.repositories.outreach_repository import OutreachRepository
from app.repositories.research_repository import ResearchRepository
from app.schemas.ai import (
    OutreachContent,
    OutreachDraftRead,
    ResearchContent,
    ResearchReportRead,
)

logger = logging.getLogger(__name__)
FALLBACK_MODEL = "local-fallback-template"


class AIService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.claude = ClaudeClient(self.settings)
        self.lead_repository = LeadRepository(db)
        self.research_repository = ResearchRepository(db)
        self.outreach_repository = OutreachRepository(db)
        self.audit_repository = AuditLogRepository(db)

    def research_lead(
        self,
        lead_id: uuid.UUID,
        *,
        additional_context: str | None = None,
    ) -> ResearchReportRead:
        lead = self.lead_repository.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")
        company = lead.company
        if not company:
            raise AppException(
                "Add company details to this lead before requesting company research",
                code="company_context_required",
                status_code=422,
            )

        content, generation_status, model_name, sources = self._research_content(
            company,
            lead,
            additional_context,
        )
        report = ResearchReport(
            company_id=company.id,
            lead_id=lead.id,
            provider="anthropic",
            model_name=model_name,
            status=generation_status,
            summary=content.summary,
            business_needs=content.business_needs,
            product_opportunities=content.product_opportunities,
            evidence_notes=content.evidence_notes,
            uncertainties=content.uncertainties,
            raw_metadata={
                "generation_status": generation_status,
                "industry": content.industry,
                "business_model": content.business_model,
                "employee_range": content.employee_range,
                "products_services": content.products_services,
                "potential_customer_fit": content.potential_customer_fit,
                "confidence_score": content.confidence_score,
                "sources": sources,
                "unknown_fields": content.unknown_fields,
            },
        )
        self.research_repository.create(report)
        self.audit_repository.record(
            action="company.researched",
            entity_type="lead",
            entity_id=str(lead.id),
            changes={"status": generation_status, "model": model_name},
        )
        self.db.commit()
        self.db.refresh(report)
        return _serialize_research_report(report)

    def list_research(self, lead_id: uuid.UUID) -> list[ResearchReportRead]:
        if not self.lead_repository.get_by_id(lead_id):
            raise NotFoundError(f"Lead '{lead_id}' not found")
        return [
            _serialize_research_report(report)
            for report in self.research_repository.list_for_lead(lead_id)
        ]

    def generate_outreach(
        self,
        lead_id: uuid.UUID,
        *,
        tone: str = "consultative",
        additional_context: str | None = None,
    ) -> OutreachDraftRead:
        lead = self.lead_repository.get_by_id(lead_id)
        if not lead:
            raise NotFoundError(f"Lead '{lead_id}' not found")

        try:
            reports = self.research_repository.list_for_lead(lead_id)
            latest_score = next((score for score in lead.scores if score.is_latest), None)
            generated = self.claude.generate_json(
                build_outreach_prompt(
                    lead,
                    lead.company,
                    tone,
                    additional_context,
                    research=(
                        {
                            "summary": reports[0].summary,
                            "business_model": reports[0].raw_metadata.get("business_model"),
                            "products_services": reports[0].raw_metadata.get(
                                "products_services", []
                            ),
                            "potential_customer_fit": reports[0].raw_metadata.get(
                                "potential_customer_fit"
                            ),
                            "sources": reports[0].raw_metadata.get("sources", []),
                            "uncertainties": reports[0].uncertainties,
                            "status": reports[0].status,
                        }
                        if reports
                        else None
                    ),
                    score=(
                        {
                            "score": latest_score.score,
                            "category": latest_score.category,
                            "recommended_action": latest_score.recommended_action,
                        }
                        if latest_score
                        else None
                    ),
                )
            )
            content = OutreachContent.model_validate(generated)
            subject = content.subject.strip()
            body = content.body.strip()
            if not subject or not body:
                raise ValueError("Claude returned an empty email draft")
            model_name = self.settings.ANTHROPIC_MODEL
            generation_status = "generated"
        except (ClaudeUnavailableError, KeyError, TypeError, ValueError) as exc:
            logger.info(
                "Using local outreach draft fallback",
                extra={"lead_id": str(lead.id), "reason_type": type(exc).__name__},
            )
            company_name = lead.company.name if lead.company else None
            industry = lead.company.industry if lead.company else None
            subject, body = _fallback_outreach(lead.first_name, company_name, industry)
            model_name = FALLBACK_MODEL
            generation_status = "fallback"

        context_used: dict[str, Any] = {
            "company_name": lead.company.name if lead.company else None,
            "industry": lead.company.industry if lead.company else None,
            "job_title": lead.job_title,
            "generation_status": generation_status,
            "research_report_id": str(reports[0].id) if reports else None,
            "lead_score_id": str(latest_score.id) if latest_score else None,
        }
        draft = OutreachDraft(
            lead_id=lead.id,
            subject=subject[:255],
            body=body[:10000],
            tone=tone,
            status=str(OutreachStatus.DRAFT),
            model_name=model_name,
            context_used=context_used,
        )
        self.outreach_repository.create(draft)
        self.audit_repository.record(
            action="outreach.generated",
            entity_type="lead",
            entity_id=str(lead.id),
            changes={"generation_status": generation_status},
        )
        self.db.commit()
        self.db.refresh(draft)
        return OutreachDraftRead.model_validate(draft)

    def list_outreach(self, lead_id: uuid.UUID) -> list[OutreachDraftRead]:
        if not self.lead_repository.get_by_id(lead_id):
            raise NotFoundError(f"Lead '{lead_id}' not found")
        return [
            OutreachDraftRead.model_validate(draft)
            for draft in self.outreach_repository.list_for_lead(lead_id)
        ]

    def update_outreach(
        self,
        draft_id: uuid.UUID,
        updates: dict[str, Any],
    ) -> OutreachDraftRead:
        draft = self.outreach_repository.get_by_id(draft_id)
        if not draft:
            raise NotFoundError(f"Outreach draft '{draft_id}' not found")
        changes = {key: value for key, value in updates.items() if value is not None}
        if "status" in changes:
            if changes["status"] == str(OutreachStatus.APPROVED):
                draft.approved_at = datetime.now(UTC)
            else:
                draft.approved_at = None
        for key, value in changes.items():
            setattr(draft, key, value)
        self.audit_repository.record(
            action="outreach.updated",
            entity_type="outreach_draft",
            entity_id=str(draft.id),
            changes={"fields": sorted(changes)},
        )
        self.db.commit()
        self.db.refresh(draft)
        return OutreachDraftRead.model_validate(draft)

    def _research_content(self, company, lead, additional_context):
        try:
            response, sources = self.claude.generate_research_json(
                build_research_prompt(company, lead, additional_context)
            )
            return (
                ResearchContent.model_validate(response),
                str(ResearchStatus.COMPLETED),
                self.settings.ANTHROPIC_MODEL,
                sources,
            )
        except (ClaudeUnavailableError, ValidationError) as exc:
            logger.info(
                "Using company research fallback",
                extra={"lead_id": str(lead.id), "reason_type": type(exc).__name__},
            )
            return (
                ResearchContent(
                    summary=(
                        f"Saved company profile for {company.name}. Claude was unavailable, "
                        "so no external company research was performed."
                    ),
                    industry=company.industry,
                    employee_range=company.employee_range,
                    evidence_notes=[
                        value
                        for value in (company.industry, company.employee_range, company.country)
                        if value
                    ],
                    uncertainties=[
                        "AI research is unavailable; verify all company assumptions manually."
                    ],
                    unknown_fields=[
                        field
                        for field, value in (
                            ("industry", company.industry),
                            ("employee_range", company.employee_range),
                            ("business_model", None),
                            ("products_services", None),
                            ("potential_customer_fit", None),
                        )
                        if not value
                    ],
                ),
                str(ResearchStatus.FALLBACK),
                FALLBACK_MODEL,
                [],
            )


def _serialize_research_report(report: ResearchReport) -> ResearchReportRead:
    result = ResearchReportRead.model_validate(report).model_dump()
    metadata = report.raw_metadata
    for key in (
        "industry",
        "business_model",
        "employee_range",
        "products_services",
        "potential_customer_fit",
        "confidence_score",
        "sources",
        "unknown_fields",
    ):
        if key in metadata:
            result[key] = metadata[key]
    return ResearchReportRead.model_validate(result)


def _fallback_outreach(
    first_name: str,
    company_name: str | None,
    industry: str | None,
) -> tuple[str, str]:
    company = company_name or "your team"
    focus = f" around {industry}" if industry else ""
    subject = f"A question for {company}"
    body = (
        f"Hi {first_name},\n\n"
        f"I'm reaching out to learn how {company} is thinking about priorities{focus}. "
        "If this is relevant to your work, would you be open to a brief conversation?\n\n"
        "Best,\n"
        "Your name"
    )
    return subject, body
