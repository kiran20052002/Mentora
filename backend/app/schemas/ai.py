from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


LeadScoreState = Literal["active", "overridden", "dismissed"]
DraftKind = Literal["follow_up", "fee_reminder"]
DraftStatus = Literal["draft", "approved", "sending", "sent", "failed"]
RetentionRisk = Literal["high", "moderate"]


class LeadScoreRecord(BaseModel):
    id: str
    organization_id: str
    lead_id: str
    rule_score: int = Field(ge=0, le=100)
    score: int = Field(ge=0, le=100)
    factors: dict[str, Any]
    explanation: str | None = None
    state: LeadScoreState = "active"
    override_reason: str | None = None
    scored_by: str
    reviewed_by: str | None = None
    created_at: datetime
    updated_at: datetime


class LeadScorePublic(LeadScoreRecord):
    model_config = ConfigDict(from_attributes=True)


class LeadScoreOverrideRequest(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: str = Field(..., min_length=2, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("A reason is required.")
        return value


class LeadScoreDismissRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("A reason is required.")
        return value


class AIDraftRecord(BaseModel):
    id: str
    organization_id: str
    kind: DraftKind
    lead_id: str | None = None
    student_id: str | None = None
    fee_id: str | None = None
    recipient_email: str
    subject: str
    body: str
    status: DraftStatus = "draft"
    created_by: str
    created_at: datetime
    approved_by: str | None = None
    approved_at: datetime | None = None
    delivered_at: datetime | None = None
    delivery_error: str | None = None


class AIDraftPublic(AIDraftRecord):
    model_config = ConfigDict(from_attributes=True)


DraftTone = Literal["warm", "professional", "brief"]


class FollowUpDraftRequest(BaseModel):
    """Optional tutor guidance for generating a follow-up email."""

    tone: DraftTone = "warm"
    instructions: str | None = Field(default=None, max_length=500)

    @field_validator("instructions")
    @classmethod
    def strip_instructions(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class AIDraftUpdateRequest(BaseModel):
    subject: str = Field(..., min_length=2, max_length=200)
    body: str = Field(..., min_length=2, max_length=8000)

    @field_validator("subject", "body")
    @classmethod
    def strip_text(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Draft text cannot be empty.")
        return value


class RetentionInsightRecord(BaseModel):
    id: str
    organization_id: str
    student_id: str
    student_name: str
    risk_level: RetentionRisk
    heuristic_score: int = Field(ge=0, le=100)
    assessment_type: Literal["heuristic_indicator"] = "heuristic_indicator"
    evidence: dict[str, Any]
    recommendation: str
    generated_at: datetime
    feedback: list[dict[str, Any]] = Field(default_factory=list)


class RetentionInsightPublic(RetentionInsightRecord):
    model_config = ConfigDict(from_attributes=True)


class RetentionFeedbackRequest(BaseModel):
    feedback: str = Field(..., min_length=2, max_length=1000)

    @field_validator("feedback")
    @classmethod
    def strip_feedback(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Feedback cannot be empty.")
        return value


class AIUsageRecord(BaseModel):
    id: str
    organization_id: str
    feature: str
    model: str
    requested_at: datetime
    latency_ms: int = Field(ge=0)
    success: bool
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    error_code: str | None = None


class FeeAssistantRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Please enter a specific fee question.")
        return value


class FeeAssistantResponse(BaseModel):
    answer: str
    supporting_records: list[dict[str, Any]]


class CopilotRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Please enter a CRM question.")
        return value


class CopilotResponse(BaseModel):
    answer: str
    filters: dict[str, Any] = Field(default_factory=dict)
    supporting_records: list[dict[str, Any]] = Field(default_factory=list)


class AgentRequest(BaseModel):
    query: str | None = Field(default=None, min_length=3, max_length=1000)
    message: str | None = Field(default=None, min_length=3, max_length=1000)
    question: str | None = Field(default=None, min_length=3, max_length=1000)
    session_id: str | None = Field(default=None, min_length=1, max_length=100)

    @field_validator("query", "message", "question")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    def resolved_query(self) -> str:
        value = self.message or self.query or self.question
        if not value:
            raise ValueError("Please enter a CRM request.")
        return value


class AgentResponse(BaseModel):
    session_id: str | None = None
    answer: str
    intention: str
    tools_used: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    supporting_records: list[dict[str, Any]] = Field(default_factory=list)


class AgentSessionRecord(BaseModel):
    id: str
    organization_id: str
    user_id: str
    title: str
    created_at: datetime
    updated_at: datetime


class AgentSessionPublic(AgentSessionRecord):
    model_config = ConfigDict(from_attributes=True)


class AgentMessageRecord(BaseModel):
    id: str
    session_id: str
    organization_id: str
    user_id: str
    role: Literal["user", "agent"]
    text: str
    created_at: datetime


class AgentSessionRenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=80)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Title cannot be empty.")
        return value


class AgentSessionDetail(BaseModel):
    session: AgentSessionPublic
    messages: list[AgentMessageRecord]
