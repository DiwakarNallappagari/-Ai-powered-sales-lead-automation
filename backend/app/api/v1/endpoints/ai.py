import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.schemas.ai import (
    OutreachDraftRead,
    OutreachDraftUpdate,
    OutreachRequest,
    ResearchReportRead,
    ResearchRequest,
)
from app.services.ai_service import AIService

router = APIRouter(prefix="/leads", tags=["AI assistance"])
outreach_router = APIRouter(prefix="/outreach-drafts", tags=["AI assistance"])


@router.post("/{lead_id}/research", response_model=ResearchReportRead)
def research_company(
    lead_id: uuid.UUID,
    payload: ResearchRequest | None = None,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> ResearchReportRead:
    return AIService(db, settings).research_lead(
        lead_id,
        additional_context=payload.additional_context if payload else None,
    )


@router.get("/{lead_id}/research", response_model=list[ResearchReportRead])
def list_company_research(
    lead_id: uuid.UUID,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> list[ResearchReportRead]:
    return AIService(db, settings).list_research(lead_id)


@router.post("/{lead_id}/generate-outreach", response_model=OutreachDraftRead)
def generate_outreach(
    lead_id: uuid.UUID,
    payload: OutreachRequest | None = None,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> OutreachDraftRead:
    request = payload or OutreachRequest()
    return AIService(db, settings).generate_outreach(
        lead_id,
        tone=request.tone,
        additional_context=request.additional_context,
    )


@router.get("/{lead_id}/outreach", response_model=list[OutreachDraftRead])
def list_outreach_drafts(
    lead_id: uuid.UUID,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> list[OutreachDraftRead]:
    return AIService(db, settings).list_outreach(lead_id)


@outreach_router.patch("/{draft_id}", response_model=OutreachDraftRead)
def update_outreach_draft(
    draft_id: uuid.UUID,
    payload: OutreachDraftUpdate,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> OutreachDraftRead:
    return AIService(db, settings).update_outreach(
        draft_id,
        payload.model_dump(exclude_unset=True),
    )
