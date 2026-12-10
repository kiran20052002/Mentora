from datetime import date, timedelta
from types import SimpleNamespace
from typing import Sequence

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import BaseTool

from app.core.exceptions import AuthorizationError
from app.repositories.store import store
import app.services.ai_service as ai_service_module
from app.services.email_service import EmailDeliveryError
from app.services.ai_service import ai_service
from app.services.crm_tools import CRMToolFactory
from app.services.llm_provider import LLMProvider, LLMProviderError, LLMResult


class FakeLLMProvider(LLMProvider):
    def __init__(self, responses: list[AIMessage]) -> None:
        self.responses = list(responses)
        self.calls = 0

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        tools: Sequence[BaseTool] | None = None,
    ) -> LLMResult:
        return self._next()

    async def complete_messages(
        self,
        *,
        messages: list[BaseMessage],
        tools: Sequence[BaseTool] | None = None,
    ) -> LLMResult:
        self.calls += 1
        return self._next()

    def _next(self) -> LLMResult:
        message = self.responses.pop(0)
        text = message.content if isinstance(message.content, str) else ""
        return LLMResult(text, 20, 10, message)


class FakeEmailService:
    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send(self, *, recipient: str, subject: str, body: str) -> None:
        self.sent.append(
            {"recipient": recipient, "subject": subject, "body": body}
        )


class FailingEmailService:
    def send(self, *, recipient: str, subject: str, body: str) -> None:
        raise EmailDeliveryError("email_delivery_failed")


class FailingLLMProvider(LLMProvider):
    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        tools: Sequence[BaseTool] | None = None,
    ) -> LLMResult:
        raise LLMProviderError("provider_timeout")

    async def complete_messages(
        self,
        *,
        messages: list[BaseMessage],
        tools: Sequence[BaseTool] | None = None,
    ) -> LLMResult:
        raise LLMProviderError("provider_timeout")


def _register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "name": "AI Test Owner",
            "email": email,
            "password": "StrongPass1",
            "organization_name": "AI Test Academy",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_lead(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    *,
    email: str | None = None,
) -> dict:
    contact = client.post(
        "/contacts",
        headers=headers,
        json={
            "parent_name": f"{name} Parent",
            "email": email or f"{name.split()[0].lower()}@example.com",
            "phone": "+91-9876500001",
        },
    ).json()
    response = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact["id"],
            "student_name": name,
            "grade": "Grade 8",
            "subject": "Mathematics",
            "source": "referral",
            "preferred_batch": "Morning Math",
        },
    )
    assert response.status_code == 201
    return response.json()


def _create_student(client: TestClient, headers: dict[str, str], name: str) -> dict:
    lead = _create_lead(client, headers, name)
    assert client.patch(
        f"/leads/{lead['id']}/stage",
        headers=headers,
        json={"stage": "Qualified"},
    ).status_code == 200
    response = client.post(f"/leads/{lead['id']}/convert", headers=headers)
    assert response.status_code == 201
    return response.json()


def test_lead_score_explanation_override_dismissal_and_org_scope(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-score@example.com")
    other_org = _register(client, "ai-score-other@example.com")
    lead = _create_lead(client, headers, "Aarav Mehta")

    response = client.post(f"/ai/leads/{lead['id']}/score", headers=headers)
    assert response.status_code == 201, response.text
    score = response.json()
    assert score["score"] == score["rule_score"]
    assert score["factors"]["scoring_version"] == "rule-v1"
    assert score["factors"]["source"]["points"] == 10
    assert score["organization_id"] != ""

    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider([AIMessage(content="A referral and recent engagement increased this heuristic score.")]),
    )
    explained = client.post(
        f"/ai/leads/{lead['id']}/score/explanation",
        headers=headers,
    )
    assert explained.status_code == 200
    assert "heuristic score" in explained.json()["explanation"]

    override = client.post(
        f"/ai/leads/{lead['id']}/score/override",
        headers=headers,
        json={"score": 82, "reason": "Tutor confirmed strong family intent."},
    )
    assert override.status_code == 200
    assert override.json()["score"] == 82
    assert override.json()["rule_score"] == score["rule_score"]
    assert override.json()["state"] == "overridden"
    assert override.json()["reviewed_by"]
    assert client.post(
        f"/ai/leads/{lead['id']}/score/dismiss",
        headers=headers,
        json={"reason": "Not relevant"},
    ).status_code == 409
    assert client.get(
        f"/ai/leads/{lead['id']}/score",
        headers=other_org,
    ).status_code == 403

    dismissed_lead = _create_lead(client, headers, "Mira Rao")
    assert client.post(
        f"/ai/leads/{dismissed_lead['id']}/score",
        headers=headers,
    ).status_code == 201
    dismissed = client.post(
        f"/ai/leads/{dismissed_lead['id']}/score/dismiss",
        headers=headers,
        json={"reason": "Tutor reviewed and dismissed."},
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["state"] == "dismissed"


def test_follow_up_draft_requires_review_approval_and_explicit_send(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-follow-up@example.com")
    other_org = _register(client, "ai-follow-up-other@example.com")
    lead = _create_lead(client, headers, "Diya Shah")
    email_service = FakeEmailService()
    monkeypatch.setattr(ai_service, "_email_service", email_service)
    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider(
            [
                AIMessage(
                    content='{"subject":"Checking in about Mathematics","body":"Hi Diya, would you like to discuss a suitable trial time?"}'
                )
            ]
        ),
    )

    response = client.post(
        f"/ai/leads/{lead['id']}/follow-up/drafts",
        headers=headers,
    )
    assert response.status_code == 201, response.text
    draft = response.json()
    assert draft["status"] == "draft"
    assert draft["recipient_email"] == "diya@example.com"
    assert client.get(
        f"/ai/drafts?lead_id={lead['id']}",
        headers=headers,
    ).json()[0]["id"] == draft["id"]
    assert client.get(
        f"/ai/drafts?lead_id={lead['id']}",
        headers=other_org,
    ).status_code == 403
    assert client.post(
        f"/ai/drafts/{draft['id']}/send",
        headers=headers,
    ).status_code == 409
    assert client.patch(
        f"/ai/drafts/{draft['id']}",
        headers=other_org,
        json={"subject": "Changed", "body": "Changed"},
    ).status_code == 403

    edited = client.patch(
        f"/ai/drafts/{draft['id']}",
        headers=headers,
        json={"subject": "Tutor-edited subject", "body": "Tutor-edited body."},
    )
    assert edited.status_code == 200
    approved = client.post(
        f"/ai/drafts/{draft['id']}/approve",
        headers=headers,
    )
    assert approved.status_code == 200
    assert approved.json()["approved_by"]
    assert approved.json()["status"] == "approved"
    sent = client.post(
        f"/ai/drafts/{draft['id']}/send",
        headers=headers,
    )
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"
    assert sent.json()["delivered_at"]
    assert email_service.sent == [
        {
            "recipient": "diya@example.com",
            "subject": "Tutor-edited subject",
            "body": "Tutor-edited body.",
        }
    ]


def test_fee_assistant_is_read_only_and_reminders_need_approval(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-fee@example.com")
    student = _create_student(client, headers, "Kabir Rao")
    fee = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Term fees",
            "fee_type": "one_time",
            "amount": 5000,
        },
    ).json()
    email_service = FakeEmailService()
    monkeypatch.setattr(ai_service, "_email_service", email_service)
    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider(
            [
                AIMessage(content="The current outstanding amount is 5000."),
                AIMessage(
                    content='{"subject":"Term fees reminder","body":"Hello, the outstanding balance is 5000. Please contact the institute if you have questions."}'
                ),
            ]
        ),
    )

    answer = client.post(
        f"/ai/students/{student['id']}/fees/answer",
        headers=headers,
        json={"question": "How much is outstanding?"},
    )
    assert answer.status_code == 200
    assert answer.json()["supporting_records"][0]["outstanding_amount"] == 5000

    draft_response = client.post(
        f"/ai/students/{student['id']}/fees/{fee['id']}/reminder-draft",
        headers=headers,
    )
    assert draft_response.status_code == 201
    draft = draft_response.json()
    assert draft["kind"] == "fee_reminder"
    assert client.post(
        f"/ai/drafts/{draft['id']}/send",
        headers=headers,
    ).status_code == 409
    assert client.get("/payments", headers=headers).json() == []
    current_fee = client.get(f"/fees/{fee['id']}", headers=headers).json()
    assert current_fee["outstanding_amount"] == 5000
    assert email_service.sent == []


def test_retention_heuristics_use_real_records_and_capture_feedback(
    client: TestClient,
) -> None:
    headers = _register(client, "ai-retention@example.com")
    other_org = _register(client, "ai-retention-other@example.com")
    student = _create_student(client, headers, "Riya Nair")
    today = date.today()
    batch = client.post(
        "/batches",
        headers=headers,
        json={
            "name": "Morning Math",
            "subject": "Mathematics",
            "grade": "Grade 8",
            "schedule": "Mon/Wed",
            "capacity": 10,
            "assigned_tutor": "Tutor One",
        },
    ).json()
    assert client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": student["id"]},
    ).status_code == 200

    for offset in range(4):
        session = client.post(
            "/attendance/sessions",
            headers=headers,
            json={
                "batch_id": batch["id"],
                "session_date": (today - timedelta(days=offset * 3)).isoformat(),
            },
        ).json()
        assert client.post(
            f"/attendance/sessions/{session['id']}/records",
            headers=headers,
            json={
                "student_id": student["id"],
                "status": "Absent" if offset < 2 else "Present",
            },
        ).status_code == 201

    for offset, marks in enumerate((35, 40)):
        test = client.post(
            "/tests",
            headers=headers,
            json={
                "batch_id": batch["id"],
                "title": f"Quiz {offset}",
                "test_date": (today - timedelta(days=offset * 5)).isoformat(),
                "max_marks": 100,
            },
        ).json()
        assert client.post(
            f"/tests/{test['id']}/results",
            headers=headers,
            json={"student_id": student["id"], "marks": marks},
        ).status_code == 201

    response = client.post("/ai/retention/insights/generate", headers=headers)
    assert response.status_code == 200, response.text
    insight = response.json()[0]
    assert insight["assessment_type"] == "heuristic_indicator"
    assert insight["evidence"]["attendance_entries"] == 4
    assert insight["evidence"]["recent_average_percentage"] == 37.5
    assert "attendance_below_75_percent" in insight["evidence"]["indicators"]
    assert "not validated predictions" not in insight["recommendation"].lower()

    feedback = client.post(
        f"/ai/retention/insights/{insight['id']}/feedback",
        headers=headers,
        json={"feedback": "Family confirmed transport is the main attendance issue."},
    )
    assert feedback.status_code == 200
    assert len(feedback.json()["feedback"]) == 1
    assert client.get(
        "/ai/retention/insights",
        headers=other_org,
    ).json() == []


def test_copilot_uses_scoped_read_only_tools_and_returns_evidence(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-copilot@example.com")
    other_org = _register(client, "ai-copilot-other@example.com")
    lead = _create_lead(client, headers, "Anaya Das")
    foreign_lead = _create_lead(client, other_org, "Foreign Learner")
    provider = FakeLLMProvider(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_leads",
                        "args": {"stage": "Inquiry", "limit": 10},
                        "id": "call-search",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="I found the current Inquiry lead and included its CRM record."),
        ]
    )
    monkeypatch.setattr(ai_service, "_provider", provider)

    response = client.post(
        "/ai/copilot",
        headers=headers,
        json={"query": "Show me the current inquiry leads"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert "Inquiry lead" in result["answer"]
    assert result["supporting_records"][0]["id"] == lead["id"]
    assert foreign_lead["id"] not in str(result["supporting_records"])
    assert provider.calls == 2

    foreign_student = _create_student(client, other_org, "Foreign Student")
    fee_tool = next(
        item
        for item in CRMToolFactory(store=store, org_id=lead["organization_id"]).create_tools()
        if item.name == "get_student_fees"
    )
    try:
        fee_tool.invoke({"student_id": foreign_student["id"]})
    except AuthorizationError:
        pass
    else:
        raise AssertionError("CRM tool returned another organization's student fees.")

    own_student = _create_student(client, headers, "Attendance Learner")
    batch = client.post(
        "/batches",
        headers=headers,
        json={
            "name": "Attendance Batch",
            "subject": "Mathematics",
            "grade": "Grade 8",
            "schedule": "Weekdays 9 AM",
            "capacity": 20,
            "assigned_tutor": "Tutor One",
        },
    )
    assert batch.status_code == 201
    batch_id = batch.json()["id"]
    assert client.post(
        f"/batches/{batch_id}/students",
        headers=headers,
        json={"student_id": own_student["id"]},
    ).status_code == 200

    today = date.today()
    for offset in range(4):
        session = client.post(
            "/attendance/sessions",
            headers=headers,
            json={
                "batch_id": batch_id,
                "session_date": (today - timedelta(days=offset)).isoformat(),
            },
        )
        assert session.status_code == 201
        assert client.post(
            f"/attendance/sessions/{session.json()['id']}/records",
            headers=headers,
            json={"student_id": own_student["id"], "status": "Present"},
        ).status_code == 201

    attendance_tool = next(
        item
        for item in CRMToolFactory(store=store, org_id=lead["organization_id"]).create_tools()
        if item.name == "search_students_by_attendance"
    )
    attendance_result = attendance_tool.invoke(
        {"threshold": 75, "comparison": "above", "days": 30, "limit": 20}
    )
    assert "Attendance Learner" in attendance_result
    assert '"attendance_percentage": 100.0' in attendance_result

    attendance_provider = FakeLLMProvider(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_students_by_attendance",
                        "args": {
                            "threshold": 75,
                            "comparison": "above",
                            "days": 30,
                            "limit": 20,
                        },
                        "id": "call-attendance",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(
                content="Result: Students are available.\nSupported filter: internal details."
            ),
        ]
    )
    monkeypatch.setattr(ai_service, "_provider", attendance_provider)
    attendance_response = client.post(
        "/ai/copilot",
        headers=headers,
        json={"query": "Which students have attendance above 75 percent?"},
    )
    assert attendance_response.status_code == 200
    attendance_answer = attendance_response.json()["answer"]
    assert "Students with attendance above 75%:" in attendance_answer
    assert "Attendance Learner (100%)" in attendance_answer
    assert "Result:" not in attendance_answer
    assert "Supported filter" not in attendance_answer


def test_central_agent_reports_intention_and_plan(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-agent@example.com")
    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider([
            AIMessage(content="Reviewing attendance records is the next recommended action.")
        ]),
    )

    response = client.post(
        "/ai/agent",
        headers=headers,
        json={"message": "Which students need attendance attention?"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["intention"] == "attendance_analysis"
    assert "search_students_by_attendance" in result["tools_used"]
    assert len(result["steps"]) == 3


def test_agent_sessions_persist_user_and_agent_messages(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-session@example.com")
    created = client.post("/ai/sessions", headers=headers)
    assert created.status_code == 201
    session_id = created.json()["id"]

    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider([
            AIMessage(content="Aarav's outstanding fee is 1250."),
        ]),
    )

    response = client.post(
        "/ai/agent",
        headers=headers,
        json={
            "message": "What is Aarav's outstanding fee?",
            "session_id": session_id,
        },
    )
    assert response.status_code == 200
    assert response.json()["session_id"] == session_id

    detail = client.get(f"/ai/sessions/{session_id}", headers=headers)
    assert detail.status_code == 200
    messages = detail.json()["messages"]
    assert [message["role"] for message in messages] == ["user", "agent"]
    assert messages[0]["text"] == "What is Aarav's outstanding fee?"
    assert "1250" in messages[1]["text"]


def test_agent_lists_students_with_outstanding_fees(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-outstanding-fees@example.com")
    student = _create_student(client, headers, "Fee Balance Learner")
    fee_response = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Tuition Balance",
            "fee_type": "one_time",
            "amount": 1250,
        },
    )
    assert fee_response.status_code == 201

    provider = FakeLLMProvider(
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_students_with_outstanding_fees",
                        "args": {"limit": 20},
                        "id": "call-outstanding-fees",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="The student has an outstanding fee balance."),
        ]
    )
    monkeypatch.setattr(ai_service, "_provider", provider)

    response = client.post(
        "/ai/agent",
        headers=headers,
        json={"message": "Show the students with outstanding fees."},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["intention"] == "fee_assistance"
    assert "search_students_with_outstanding_fees" in result["tools_used"]
    assert "Fee Balance Learner: 1250" in result["answer"]
    assert result["supporting_records"][0]["student_name"] == "Fee Balance Learner"


def test_copilot_rejects_write_request_and_usage_is_sanitized(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-limits@example.com")
    lead = _create_lead(client, headers, "Nila Roy")
    score = client.post(f"/ai/leads/{lead['id']}/score", headers=headers).json()
    settings = SimpleNamespace(
        groq_model="openai/gpt-oss-120b",
        ai_request_timeout_seconds=10,
    )
    monkeypatch.setattr(ai_service_module, "get_settings", lambda: settings)
    copilot_provider = FakeLLMProvider(
        [AIMessage(content="I cannot mark fees paid or change CRM records.")]
    )
    monkeypatch.setattr(ai_service, "_provider", copilot_provider)
    blocked_write = client.post(
        "/ai/copilot",
        headers=headers,
        json={"query": f"Mark the fee for student {lead['id']} paid"},
    )
    assert blocked_write.status_code == 200
    assert "cannot" in blocked_write.json()["answer"].lower()
    assert copilot_provider.calls == 1

    monkeypatch.setattr(ai_service, "_provider", FailingLLMProvider())
    failed = client.post(
        f"/ai/leads/{lead['id']}/score/explanation",
        headers=headers,
    )
    assert failed.status_code == 503
    assert "secret" not in failed.text.lower()
    assert client.get(
        f"/ai/leads/{lead['id']}/score",
        headers=headers,
    ).json()["id"] == score["id"]


def test_email_delivery_failure_is_persisted_and_can_be_reapproved(
    client: TestClient,
    monkeypatch,
) -> None:
    headers = _register(client, "ai-mail-failure@example.com")
    lead = _create_lead(client, headers, "Tara Sen")
    monkeypatch.setattr(ai_service, "_email_service", FailingEmailService())
    monkeypatch.setattr(
        ai_service,
        "_provider",
        FakeLLMProvider(
            [
                AIMessage(
                    content='{"subject":"Trial follow-up","body":"Would you like to schedule a trial?"}'
                )
            ]
        ),
    )
    draft = client.post(
        f"/ai/leads/{lead['id']}/follow-up/drafts",
        headers=headers,
    ).json()
    assert client.post(
        f"/ai/drafts/{draft['id']}/approve",
        headers=headers,
    ).status_code == 200
    failed = client.post(
        f"/ai/drafts/{draft['id']}/send",
        headers=headers,
    )
    assert failed.status_code == 503
    persisted = client.get(
        f"/ai/drafts/{draft['id']}",
        headers=headers,
    )
    assert persisted.status_code == 200
    assert persisted.json()["status"] == "failed"
    assert persisted.json()["delivery_error"] == "email_delivery_failed"
    assert client.post(
        f"/ai/drafts/{draft['id']}/approve",
        headers=headers,
    ).json()["status"] == "approved"
