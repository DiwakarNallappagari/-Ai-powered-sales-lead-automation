import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import request_id_ctx
from app.models.audit_log import AuditLog


class AuditLogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str,
        changes: dict[str, Any] | None = None,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes or {},
            request_id=request_id or request_id_ctx.get(),
        )
        self.db.add(entry)
        self.db.flush()
        return entry
