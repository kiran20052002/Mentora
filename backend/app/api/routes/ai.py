from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_organization, get_current_user
from app.repositories.store import store
from app.schemas.ai import (
    AgentSessionRenameRequest,
    FollowUpDraftRequest,
    AIDraftPublic,
    AIDraftUpdateRequest,
    AgentRequest,
    AgentResponse,
    AgentSessionDetail,
    AgentSessionPublic,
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
def get_lead_score(
    lead_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> LeadScorePublic:
    return ai_service.get_lead_score(lead_id=lead_id, org_id=current_org.id)


@router.post(
    "/leads/{lead_id}/score",
    response_model=LeadScorePublic,
    status_code=status.HTTP_201_CREATED,
)
def score_lead(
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
def override_lead_score(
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
def dismiss_lead_score(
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
    payload: FollowUpDraftRequest | None = None,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    """Generate a parent follow-up email; optional tone and tutor instructions."""
    return await ai_service.create_follow_up_draft(
        lead_id=lead_id,
        org_id=current_org.id,
        user=current_user,
        request=payload,
    )


@router.patch("/drafts/{draft_id}", response_model=AIDraftPublic)
def edit_email_draft(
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
def list_email_drafts(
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
def get_email_draft(
    draft_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    return store.get_ai_draft_for_org(draft_id=draft_id, org_id=current_org.id)


@router.post("/drafts/{draft_id}/reopen", response_model=AIDraftPublic)
def reopen_email_draft(
    draft_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AIDraftPublic:
    """Move an approved-but-unsent or failed email back to editable draft."""
    return ai_service.reopen_draft(draft_id=draft_id, org_id=current_org.id)


@router.post("/drafts/{draft_id}/approve", response_model=AIDraftPublic)
def approve_email_draft(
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
def send_approved_email_draft(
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
def list_retention_insights(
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
def generate_retention_insights(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[RetentionInsightPublic]:
    records = ai_service.generate_retention_insights(org_id=current_org.id)
    return [RetentionInsightPublic.model_validate(record) for record in records]


@router.post(
    "/retention/insights/{insight_id}/feedback",
    response_model=RetentionInsightPublic,
)
def submit_retention_feedback(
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


@router.post("/agent", response_model=AgentResponse)
async def mentora_agent(
    payload: AgentRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AgentResponse:
    return await ai_service.agent(
        org_id=current_org.id,
        user_id=current_user.id,
        query=payload.resolved_query(),
        session_id=payload.session_id,
    )


@router.post("/chat", response_model=AgentResponse)
async def mentora_agent_chat(
    payload: AgentRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AgentResponse:
    return await ai_service.agent(
        org_id=current_org.id,
        user_id=current_user.id,
        query=payload.resolved_query(),
        session_id=payload.session_id,
    )


@router.post("/sessions", response_model=AgentSessionPublic, status_code=status.HTTP_201_CREATED)
def create_agent_session(
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AgentSessionPublic:
    import uuid

    record = store.create_agent_session(
        session_id=str(uuid.uuid4()),
        org_id=current_org.id,
        user_id=current_user.id,
        title="New conversation",
    )
    return AgentSessionPublic.model_validate(record)


@router.get("/sessions", response_model=list[AgentSessionPublic])
def list_agent_sessions(
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[AgentSessionPublic]:
    records = store.list_agent_sessions(
        org_id=current_org.id,
        user_id=current_user.id,
    )
    # Hide sessions that were opened but never used, so history only shows real chats.
    used = store.agent_session_ids_with_messages(
        org_id=current_org.id, user_id=current_user.id
    )
    return [
        AgentSessionPublic.model_validate(record)
        for record in records
        if record.id in used
    ]


@router.patch("/sessions/{session_id}", response_model=AgentSessionPublic)
def rename_agent_session(
    session_id: str,
    payload: AgentSessionRenameRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AgentSessionPublic:
    """Rename one of the current user's conversations."""
    session = store.get_agent_session(
        session_id=session_id,
        org_id=current_org.id,
        user_id=current_user.id,
    )
    if session is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Agent session not found.")
    record = store.update_agent_session(session_id=session_id, title=payload.title)
    return AgentSessionPublic.model_validate(record)


@router.get("/sessions/{session_id}", response_model=AgentSessionDetail)
def get_agent_session(
    session_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> AgentSessionDetail:
    session = store.get_agent_session(
        session_id=session_id,
        org_id=current_org.id,
        user_id=current_user.id,
    )
    if session is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Agent session not found.")
    messages = store.list_agent_messages(
        session_id=session_id,
        org_id=current_org.id,
        user_id=current_user.id,
    )
    return AgentSessionDetail(
        session=AgentSessionPublic.model_validate(session),
        messages=messages,
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_agent_session(
    session_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> None:
    if not store.delete_agent_session(
        session_id=session_id,
        org_id=current_org.id,
        user_id=current_user.id,
    ):
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Agent session not found.")
    ai_service.delete_agent_session(
        org_id=current_org.id,
        session_id=session_id,
    )


