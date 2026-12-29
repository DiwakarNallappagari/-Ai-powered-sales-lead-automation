import logging
import uuid

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.services.company_enrichment_service import CompanyEnrichmentService

logger = logging.getLogger(__name__)


def run_company_enrichment_task(execution_id: uuid.UUID, bind: Engine) -> None:
    with Session(bind=bind) as db:
        try:
            CompanyEnrichmentService(db).process(execution_id)
        except Exception:
            logger.exception(
                "Company enrichment task ended in a recorded failure",
                extra={"workflow_execution_id": str(execution_id)},
            )
