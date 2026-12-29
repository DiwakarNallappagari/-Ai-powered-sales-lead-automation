import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

CSVErrorCode = Literal[
    "invalid_csv_columns",
    "validation_error",
    "duplicate_in_file",
    "duplicate_in_database",
    "database_error",
]


class CSVRowError(BaseModel):
    row_number: int = Field(ge=2, description="1-indexed CSV line number (header is line 1)")
    email: str | None = None
    code: CSVErrorCode
    reason: str
    raw_data: dict[str, Any] = Field(default_factory=dict)


class CSVImportSummary(BaseModel):
    workflow_execution_id: uuid.UUID
    filename: str
    total_rows: int = Field(ge=0)
    imported_count: int = Field(ge=0)
    duplicate_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    imported_lead_ids: list[uuid.UUID] = Field(default_factory=list)
    enrichment_execution_ids: list[uuid.UUID] = Field(default_factory=list)
    enrichment_skipped_count: int = Field(default=0, ge=0)
    enrichment_skipped_reason: str | None = None
    errors: list[CSVRowError] = Field(default_factory=list)


class DuplicateGroup(BaseModel):
    reason: str
    key: str
    lead_ids: list[uuid.UUID]
    emails: list[str]


class DuplicateReport(BaseModel):
    total_groups: int
    groups: list[DuplicateGroup]
