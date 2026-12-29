from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    GTM_ENGINEER = "gtm_engineer"
    SALES_REP = "sales_rep"


class LeadStatus(StrEnum):
    NEW = "new"
    QUALIFIED = "qualified"
    NURTURING = "nurturing"
    DISQUALIFIED = "disqualified"
    CONTACTED = "contacted"
    CONVERTED = "converted"


class LeadScoreCategory(StrEnum):
    HIGH_PRIORITY = "high_priority"
    QUALIFIED = "qualified"
    NURTURE = "nurture"
    LOW_PRIORITY = "low_priority"


class ResearchStatus(StrEnum):
    COMPLETED = "completed"
    FALLBACK = "fallback"
    FAILED = "failed"


class OutreachStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    ARCHIVED = "archived"


class WorkflowStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class TriggerType(StrEnum):
    MANUAL = "manual"
    CSV_IMPORT = "csv_import"
    WEBHOOK = "webhook"
    SCHEDULED = "scheduled"


class WebhookEventStatus(StrEnum):
    RECEIVED = "received"
    PROCESSED = "processed"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"
    FAILED = "failed"
