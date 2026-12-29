from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.webhook_event import WebhookEvent


class WebhookRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_event_id(self, event_id: str) -> WebhookEvent | None:
        return self.db.scalar(
            select(WebhookEvent).where(WebhookEvent.event_id == event_id)
        )

    def create(self, event: WebhookEvent) -> WebhookEvent:
        self.db.add(event)
        self.db.flush()
        return event
