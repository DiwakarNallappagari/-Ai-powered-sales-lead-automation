import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.workflow_execution import WorkflowExecution


class WorkflowRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_executions(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
    ) -> tuple[list[WorkflowExecution], int]:
        stmt = select(WorkflowExecution)
        count_stmt = select(func.count(WorkflowExecution.id))
        if status:
            stmt = stmt.where(WorkflowExecution.status == status)
            count_stmt = count_stmt.where(WorkflowExecution.status == status)
        total = int(self.db.scalar(count_stmt) or 0)
        items = list(
            self.db.scalars(
                stmt.order_by(WorkflowExecution.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return items, total

    def get_by_id(self, execution_id: uuid.UUID) -> WorkflowExecution | None:
        return self.db.get(WorkflowExecution, execution_id)
