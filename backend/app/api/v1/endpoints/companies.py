import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate
from app.schemas.workflow import WorkflowExecutionRead
from app.services.company_enrichment_service import CompanyEnrichmentService
from app.services.company_service import CompanyService
from app.workers.company_enrichment import run_company_enrichment_task

router = APIRouter(prefix="/companies", tags=["companies"])


@router.post("", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
def create_company(payload: CompanyCreate, db: Session = Depends(get_db)) -> CompanyRead:
    return CompanyService(db).create_company(payload)


@router.get("", response_model=PaginatedResponse[CompanyRead])
def list_companies(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    industry: str | None = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CompanyRead]:
    return CompanyService(db).list_companies(
        page=page,
        page_size=page_size,
        search=search,
        industry=industry,
    )


@router.get("/{company_id}", response_model=CompanyRead)
def get_company(company_id: uuid.UUID, db: Session = Depends(get_db)) -> CompanyRead:
    return CompanyService(db).get_company(company_id)


@router.post(
    "/{company_id}/enrich",
    response_model=WorkflowExecutionRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def enrich_company(
    company_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> WorkflowExecutionRead:
    execution = CompanyEnrichmentService(db).queue(company_id)
    if execution.status == "pending":
        background_tasks.add_task(
            run_company_enrichment_task,
            execution.id,
            db.get_bind(),
        )
    return execution


@router.patch("/{company_id}", response_model=CompanyRead)
def update_company(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
) -> CompanyRead:
    return CompanyService(db).update_company(company_id, payload)
