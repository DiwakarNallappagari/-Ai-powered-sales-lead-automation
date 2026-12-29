from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.lead import Lead
from app.models.lead_score import LeadScore


class AnalyticsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_lead_metrics(self, now: datetime) -> dict[str, int | None]:
        active = Lead.is_archived.is_(False)
        total_leads = int(self.db.scalar(select(func.count(Lead.id)).where(active)) or 0)
        qualified_leads = int(
            self.db.scalar(
                select(func.count(Lead.id)).where(active, Lead.status == "qualified")
            )
            or 0
        )
        due_followups = int(
            self.db.scalar(
                select(func.count(Lead.id)).where(
                    active,
                    Lead.next_followup_at.is_not(None),
                    Lead.next_followup_at <= now,
                )
            )
            or 0
        )
        scored_leads = int(
            self.db.scalar(
                select(func.count(LeadScore.id))
                .join(Lead, Lead.id == LeadScore.lead_id)
                .where(active, LeadScore.is_latest.is_(True))
            )
            or 0
        )
        hot_leads = int(
            self.db.scalar(
                select(func.count(LeadScore.id))
                .join(Lead, Lead.id == LeadScore.lead_id)
                .where(
                    active,
                    LeadScore.is_latest.is_(True),
                    LeadScore.score >= 80,
                )
            )
            or 0
        )
        average_score = self.db.scalar(
            select(func.avg(LeadScore.score))
            .join(Lead, Lead.id == LeadScore.lead_id)
            .where(active, LeadScore.is_latest.is_(True))
        )
        return {
            "total_leads": total_leads,
            "qualified_leads": qualified_leads,
            "hot_leads": hot_leads,
            "due_followups": due_followups,
            "scored_leads": scored_leads,
            "average_score": round(average_score) if average_score is not None else None,
        }

    def list_pipeline_counts(self) -> list[dict[str, Any]]:
        rows = self.db.execute(
            select(Lead.status, func.count(Lead.id))
            .where(Lead.is_archived.is_(False))
            .group_by(Lead.status)
            .order_by(func.count(Lead.id).desc(), Lead.status.asc())
        )
        return [{"status": status, "count": count} for status, count in rows]

    def list_recent_audit_logs(self, limit: int) -> list[AuditLog]:
        return list(
            self.db.scalars(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            ).all()
        )

    def list_audit_history(
        self,
        *,
        page: int,
        page_size: int,
        action: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        statement = select(AuditLog)
        count_statement = select(func.count(AuditLog.id))
        if action:
            statement = statement.where(AuditLog.action == action)
            count_statement = count_statement.where(AuditLog.action == action)
        total = int(self.db.scalar(count_statement) or 0)
        records = list(
            self.db.scalars(
                statement.order_by(AuditLog.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return records, total

    def get_lead_names(self, lead_ids: set[str]) -> dict[str, str]:
        if not lead_ids:
            return {}
        parsed_ids = [UUID(lead_id) for lead_id in lead_ids]
        rows = self.db.execute(
            select(Lead.id, Lead.first_name, Lead.last_name).where(
                Lead.id.in_(parsed_ids)
            )
        )
        return {
            str(lead_id): " ".join(part for part in (first, last) if part).strip()
            for lead_id, first, last in rows
        }
