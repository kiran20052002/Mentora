from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.ai import (
    AIDraftPublic,
    AIDraftUpdateRequest,
    AIUsageSummary,
    CopilotRequest,
    CopilotResponse,
    DraftStatus,
    FeeAssistantRequest,
    FeeAssistantResponse,
    LeadScoreDismissRequest,
    LeadScoreOverrideRequest,
    LeadScorePublic,
    RetentionFeedbackRequest,
    RetentionInsightPublic,
)
from app.schemas.auth import UserRecord
from app.schemas.organization import OrganizationRecord
from app.services.ai_service import ai_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get(
    "/leads/{lead_id}/score",
    response_model=LeadScorePublic,
)
async def get_lead_score(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return ai_service.get_lead_score(lead_id=lead_id, org_id=current_org.id)


@router.post(
    "/leads/{lead_id}/score",
    response_model=LeadScorePublic,
    status_code=status.HTTP_201_CREATED,
)
async def score_lead(
    lead_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return ai_service.score_lead(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
    )


@router.post(
    "/leads/{lead_id}/score/explanation",
    response_model=LeadScorePublic,
)
async def explain_lead_score(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return await ai_service.explain_lead_score(
        lead_id=lead_id,
        org_id=current_org.id,
    )


@router.post(
    "/leads/{lead_id}/score/override",
    response_model=LeadScorePublic,
)
async def override_lead_score(
    lead_id: str,
    payload: LeadScoreOverrideRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return ai_service.override_lead_score(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        request=payload,
    )


@router.post(
    "/leads/{lead_id}/score/dismiss",
    response_model=LeadScorePublic,
)
async def dismiss_lead_score(
    lead_id: str,
    payload: LeadScoreDismissRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return ai_service.dismiss_lead_score(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        request=payload,
    )


@router.post(
    "/leads/{lead_id}/follow-up/drafts",
    response_model=AIDraftPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_follow_up_draft(
    lead_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return await ai_service.create_follow_up_draft(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
    )


@router.patch("/drafts/{draft_id}", response_model=AIDraftPublic)
async def edit_email_draft(
    draft_id: str,
    payload: AIDraftUpdateRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return ai_service.update_draft(
        draft_id=draft_id,
        org_id=current_org.id,
        request=payload,
    )


@router.get("/drafts", response_model=list[AIDraftPublic])
async def list_email_drafts(
    lead_id: str | None = None,
    student_id: str | None = None,
    status_filter: DraftStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=50),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[AIDraftPublic]:
    records = store.list_ai_drafts_for_org(
        org_id=current_org.id,
        lead_id=lead_id,
        student_id=student_id,
        status_filter=status_filter,
        limit=limit,
    )
    return [AIDraftPublic.model_validate(record) for record in records]


@router.get("/drafts/{draft_id}", response_model=AIDraftPublic)
async def get_email_draft(
    draft_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return store.get_ai_draft_for_org(draft_id=draft_id, org_id=current_org.id)


@router.post("/drafts/{draft_id}/approve", response_model=AIDraftPublic)
async def approve_email_draft(
    draft_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return ai_service.approve_draft(
        draft_id=draft_id,
        org_id=current_org.id,
        user=current_user,
    )


@router.post("/drafts/{draft_id}/send", response_model=AIDraftPublic)
async def send_approved_email_draft(
    draft_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return ai_service.send_approved_draft(
        draft_id=draft_id,
        org_id=current_org.id,
    )


@router.post(
    "/students/{student_id}/fees/answer",
    response_model=FeeAssistantResponse,
)
async def answer_fee_question(
    student_id: str,
    payload: FeeAssistantRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> FeeAssistantResponse:
    return await ai_service.answer_fee_question(
        student_id=student_id,
        org_id=current_org.id,
        question=payload.question,
    )


@router.post(
    "/students/{student_id}/fees/{fee_id}/reminder-draft",
    response_model=AIDraftPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_fee_reminder_draft(
    student_id: str,
    fee_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return await ai_service.create_fee_reminder_draft(
        student_id=student_id,
        fee_id=fee_id,
        org_id=current_org.id,
        user=current_user,
    )


@router.get(
    "/retention/insights",
    response_model=list[RetentionInsightPublic],
)
async def list_retention_insights(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[RetentionInsightPublic]:
    records = store.list_ai_retention_insights_for_org(
        org_id=current_org.id,
        limit=100,
    )
    return [RetentionInsightPublic.model_validate(record) for record in records]


@router.post(
    "/retention/insights/generate",
    response_model=list[RetentionInsightPublic],
)
async def generate_retention_insights(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[RetentionInsightPublic]:
    records = ai_service.generate_retention_insights(org_id=current_org.id)
    return [RetentionInsightPublic.model_validate(record) for record in records]


@router.post(
    "/retention/insights/{insight_id}/feedback",
    response_model=RetentionInsightPublic,
)
async def submit_retention_feedback(
    insight_id: str,
    payload: RetentionFeedbackRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> RetentionInsightPublic:
    return ai_service.add_retention_feedback(
        insight_id=insight_id,
        org_id=current_org.id,
        user=current_user,
        request=payload,
    )


@router.post("/copilot", response_model=CopilotResponse)
async def crm_copilot(
    payload: CopilotRequest,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> CopilotResponse:
    return await ai_service.copilot(
        org_id=current_org.id,
        query=payload.query,
    )


@router.get("/usage", response_model=AIUsageSummary)
async def ai_usage(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIUsageSummary:
    return ai_service.usage_summary(org_id=current_org.id)
