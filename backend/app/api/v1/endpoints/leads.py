import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.enums import LeadStatus
from app.schemas.common import PaginatedResponse
from app.schemas.import_result import CSVImportSummary, DuplicateReport
from app.schemas.lead import LeadCreate, LeadDetail, LeadRead, LeadUpdate
from app.schemas.scoring import (
    BulkScoreRequest,
    BulkScoreResponse,
    LeadScoreResponse,
    ScoreLeadRequest,
)
from app.services.csv_import_service import CSVImportService
from app.services.lead_service import LeadService
from app.services.scoring_service import ScoringService
from app.utils.csv_import import MAX_CSV_BYTES
from app.workers.company_enrichment import run_company_enrichment_task

router = APIRouter(prefix="/leads", tags=["leads"])


@router.post("", response_model=LeadRead, status_code=status.HTTP_201_CREATED)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> LeadRead:
    return LeadService(db).create_lead(payload)


@router.get("", response_model=PaginatedResponse[LeadRead])
def list_leads(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    lead_status: LeadStatus | None = Query(default=None, alias="status"),
    industry: str | None = Query(default=None, max_length=120),
    source: str | None = Query(default=None, max_length=80),
    company_id: uuid.UUID | None = Query(default=None),
    min_score: int | None = Query(default=None, ge=0, le=100),
    include_archived: bool = Query(default=False),
    sort_by: Literal["created_at", "updated_at", "first_name", "status", "score"] = Query(
        default="created_at"
    ),
    sort_dir: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[LeadRead]:
    return LeadService(db).list_leads(
        page=page,
        page_size=page_size,
        search=search,
        status=str(lead_status) if lead_status else None,
        industry=industry,
        source=source,
        company_id=company_id,
        min_score=min_score,
        include_archived=include_archived,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.post("/import", response_model=CSVImportSummary)
async def import_leads_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> CSVImportSummary:
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv") and file.content_type not in {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "text/plain",
        None,
    }:
        raise AppException(
            "Only CSV files (.csv) are supported",
            code="unsupported_file_type",
            status_code=400,
        )

    # Read up to MAX_CSV_BYTES + 1 to enforce size cap without buffering huge files.
    content = await file.read(MAX_CSV_BYTES + 1)
    await file.close()
    summary = CSVImportService(db, settings).import_leads_csv(
        filename=filename,
        content=content,
    )
    bind = db.get_bind()
    for execution_id in summary.enrichment_execution_ids:
        background_tasks.add_task(run_company_enrichment_task, execution_id, bind)
    return summary


@router.get("/duplicates", response_model=DuplicateReport)
def list_potential_duplicates(db: Session = Depends(get_db)) -> DuplicateReport:
    return CSVImportService(db).detect_potential_duplicates()


@router.post("/score-batch", response_model=BulkScoreResponse)
def score_leads_batch(
    payload: BulkScoreRequest | None = None,
    db: Session = Depends(get_db),
) -> BulkScoreResponse:
    req = payload or BulkScoreRequest()
    return ScoringService(db).bulk_score_leads(
        lead_ids=req.lead_ids,
        criteria=req.criteria,
        update_status_if_new=req.update_status_if_new,
    )


@router.post("/{lead_id}/score", response_model=LeadScoreResponse)
def score_lead(
    lead_id: uuid.UUID,
    payload: ScoreLeadRequest | None = None,
    db: Session = Depends(get_db),
) -> LeadScoreResponse:
    req = payload or ScoreLeadRequest()
    return ScoringService(db).score_lead(
        lead_id,
        criteria=req.criteria,
        update_status_if_new=req.update_status_if_new,
    )


@router.get("/{lead_id}/scores", response_model=list[LeadScoreResponse])
def get_lead_score_history(
    lead_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[LeadScoreResponse]:
    return ScoringService(db).get_score_history(lead_id)


@router.get("/{lead_id}", response_model=LeadDetail)
def get_lead(lead_id: uuid.UUID, db: Session = Depends(get_db)) -> LeadDetail:
    return LeadService(db).get_lead(lead_id)


@router.patch("/{lead_id}", response_model=LeadRead)
def update_lead(
    lead_id: uuid.UUID,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
) -> LeadRead:
    return LeadService(db).update_lead(lead_id, payload)


@router.post("/{lead_id}/archive", response_model=LeadRead)
def archive_lead(lead_id: uuid.UUID, db: Session = Depends(get_db)) -> LeadRead:
    return LeadService(db).set_archived(lead_id, archived=True)


@router.post("/{lead_id}/restore", response_model=LeadRead)
def restore_lead(lead_id: uuid.UUID, db: Session = Depends(get_db)) -> LeadRead:
    return LeadService(db).set_archived(lead_id, archived=False)
