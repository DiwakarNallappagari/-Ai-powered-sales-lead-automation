import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.workflow import WorkflowExecutionRead
from app.services.workflow_service import WorkflowService

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("", response_model=PaginatedResponse[WorkflowExecutionRead])
def list_workflows(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: Literal["pending", "running", "succeeded", "failed", "skipped"] | None = None,
    db: Session = Depends(get_db),
) -> PaginatedResponse[WorkflowExecutionRead]:
    return WorkflowService(db).list_executions(
        page=page,
        page_size=page_size,
        status=status,
    )


@router.get("/{execution_id}", response_model=WorkflowExecutionRead)
def get_workflow(
    execution_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> WorkflowExecutionRead:
    return WorkflowService(db).get_execution(execution_id)


@router.post("/{execution_id}/retry", response_model=WorkflowExecutionRead)
def retry_workflow(
    execution_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> WorkflowExecutionRead:
    return WorkflowService(db).retry_execution(execution_id)
