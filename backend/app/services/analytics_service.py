from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.analytics import (
    ActivityItem,
    AnalyticsOverview,
    AuditHistoryItem,
    PipelineCount,
)
from app.schemas.common import PaginatedResponse

ACTIVITY_LABELS = {
    "lead.created": "Lead added",
    "lead.updated": "Lead updated",
    "lead.scored": "Lead scored",
    "lead.archived": "Lead archived",
    "lead.restored": "Lead restored",
    "leads.csv_imported": "CSV import completed",
}


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.repository = AnalyticsRepository(db)

    def get_overview(self) -> AnalyticsOverview:
        metrics = self.repository.get_lead_metrics(datetime.now(UTC))
        pipeline = [
            PipelineCount(status=row["status"], count=row["count"])
            for row in self.repository.list_pipeline_counts()
        ]
        audit_logs = self.repository.list_recent_audit_logs(limit=10)
        lead_ids = {
            log.entity_id
            for log in audit_logs
            if log.entity_type == "lead"
        }
        lead_names = self.repository.get_lead_names(lead_ids)
        activity: list[ActivityItem] = []
        for log in audit_logs:
            action = log.action
            label = ACTIVITY_LABELS.get(action, action.replace(".", " ").replace("_", " "))
            if log.entity_type == "lead":
                subject = lead_names.get(log.entity_id, "Lead")
                if action == "lead.scored" and "score" in log.changes:
                    summary = f"Scored {subject} · {log.changes['score']}/100"
                else:
                    summary = f"{label} · {subject}"
            elif action == "leads.csv_imported":
                imported = log.changes.get("imported_count", 0)
                summary = f"CSV import · {imported} leads added"
            else:
                summary = label
            activity.append(
                ActivityItem(
                    id=log.id,
                    action=action,
                    summary=summary,
                    occurred_at=log.created_at,
                )
            )
        return AnalyticsOverview(
            **metrics,
            pipeline=pipeline,
            recent_activity=activity,
        )

    def get_activity_history(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        action: str | None = None,
    ) -> PaginatedResponse[AuditHistoryItem]:
        records, total = self.repository.list_audit_history(
            page=page,
            page_size=page_size,
            action=action,
        )
        return PaginatedResponse.create(
            items=[AuditHistoryItem.model_validate(record) for record in records],
            total=total,
            page=page,
            page_size=page_size,
        )
