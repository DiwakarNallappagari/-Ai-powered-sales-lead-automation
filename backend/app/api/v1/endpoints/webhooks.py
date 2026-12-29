import logging

from fastapi import APIRouter, Depends, Header, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.integrations.webhook_signatures import verify_webhook_signature
from app.schemas.webhook import LeadCreatedWebhook, WebhookResult
from app.services.webhook_service import WebhookService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])
MAX_WEBHOOK_BYTES = 64 * 1024


@router.post("/lead-events", response_model=WebhookResult, status_code=202)
async def receive_lead_event(
    request: Request,
    x_webhook_signature: str = Header(default="", alias="X-Webhook-Signature"),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> WebhookResult:
    if request.headers.get("content-length", "").isdigit() and int(
        request.headers["content-length"]
    ) > MAX_WEBHOOK_BYTES:
        raise AppException(
            "Webhook payload is too large",
            code="payload_too_large",
            status_code=413,
        )

    raw_payload = await request.body()
    if len(raw_payload) > MAX_WEBHOOK_BYTES:
        raise AppException(
            "Webhook payload is too large",
            code="payload_too_large",
            status_code=413,
        )
    secret = settings.WEBHOOK_SECRET.get_secret_value()
    if not verify_webhook_signature(raw_payload, x_webhook_signature, secret):
        logger.warning("Rejected webhook with invalid signature")
        raise AppException("Invalid webhook signature", code="invalid_signature", status_code=401)

    try:
        payload = LeadCreatedWebhook.model_validate_json(raw_payload)
    except ValidationError as exc:
        details = [
            {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors()
        ]
        raise AppException(
            "Webhook payload validation failed",
            code="invalid_webhook_payload",
            status_code=422,
            details=details,
        ) from exc

    return WebhookService(db).process_lead_created(payload)
