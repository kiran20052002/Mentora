from datetime import date, datetime, timedelta, timezone

import mongomock
import pytest

from app.core.exceptions import ConflictError
from app.repositories.mongo_store import MongoStore
from app.schemas.academic import (
    TestRecord as AcademicTestRecord,
    TestResultRecord as AcademicTestResultRecord,
)
from app.schemas.ai import AIDraftRecord
from app.schemas.batch import BatchCreateRequest
from app.schemas.contact import ContactCreateRequest
from app.schemas.attendance import AttendanceEntryRecord, AttendanceSessionRecord
from app.schemas.lead import LeadRecord
from app.schemas.student import StudentRecord


def test_mongodb_store_persists_crm_and_batch_records(monkeypatch: pytest.MonkeyPatch) -> None:
    client = mongomock.MongoClient(tz_aware=True)
    monkeypatch.setattr(
        "app.repositories.mongo_store.MongoClient",
        lambda *_args, **_kwargs: client,
    )
    first = MongoStore(mongodb_url="mongodb://test", database_name="mentora_test")
    user, organization = first.create_user_with_organization(
        name="Mongo Owner",
        email="mongo@example.com",
        hashed_password="hashed",
        organization_name="Mongo Academy",
    )
    contact = first.create_contact(
        org_id=organization.id,
        payload=ContactCreateRequest(
            parent_name="Parent Name",
            phone="+91-9876500001",
        ),
    )
    batch = first.create_batch(
        org_id=organization.id,
        payload=BatchCreateRequest(
            name="Mongo Batch",
            subject="Science",
            grade="Grade 8",
            schedule="Saturday 10 AM",
            capacity=1,
            assigned_tutor="Tutor Name",
        ),
    )
    student = StudentRecord(
        id="student-1",
        organization_id=organization.id,
        lead_id="lead-1",
        contact_id=contact.id,
        student_name="Mongo Student",
        grade="Grade 8",
        subject="Science",
        enrolled_at=user.created_at,
        created_at=user.created_at,
        updated_at=user.created_at,
    )
    first._students_by_id[student.id] = student
    first.assign_student_to_batch(
        batch_id=batch.id,
        student_id=student.id,
        org_id=organization.id,
    )

    restarted = MongoStore(mongodb_url="mongodb://test", database_name="mentora_test")
    restored_user = restarted.get_user_by_email("mongo@example.com")
    assert restored_user is not None
    assert restored_user.id == user.id
    restored_organization = restarted.get_organization_by_id(organization.id)
    assert restored_organization is not None
    assert restored_organization.name == "Mongo Academy"
    assert restarted.get_contact_public_for_org(
        contact_id=contact.id, org_id=organization.id
    ).parent_name == "Parent Name"
    restored_batch = restarted.get_batch_public_for_org(
        batch_id=batch.id, org_id=organization.id
    )
    assert restored_batch.student_ids == [student.id]
    assert restarted.list_batch_students(
        batch_id=batch.id, org_id=organization.id
    )[0].student_name == "Mongo Student"

    with pytest.raises(ConflictError, match="capacity"):
        restarted.assign_student_to_batch(
            batch_id=batch.id,
            student_id="another-student",
            org_id=organization.id,
        )


def test_mongodb_analytics_uses_scoped_lead_source_aggregation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = mongomock.MongoClient(tz_aware=True)
    monkeypatch.setattr(
        "app.repositories.mongo_store.MongoClient",
        lambda *_args, **_kwargs: client,
    )
    store = MongoStore(mongodb_url="mongodb://test", database_name="analytics_test")
    _, organization = store.create_user_with_organization(
        name="Analytics Owner",
        email="mongo-analytics@example.com",
        hashed_password="hashed",
        organization_name="Analytics Academy",
    )
    now = datetime.now(timezone.utc)
    report_date = now.date()
    for lead_id, stage, source in (
        ("enrolled-lead", "Enrolled", "website"),
        ("open-lead", "Inquiry", "website"),
        ("other-source", "Enrolled", "referral"),
    ):
        store._leads_by_id[lead_id] = LeadRecord(
            id=lead_id,
            organization_id=organization.id,
            contact_id="contact",
            student_name=lead_id,
            grade="Grade 8",
            subject="Mathematics",
            source=source,
            stage=stage,
            created_at=now,
            updated_at=now,
        )

    report = store.get_analytics_report(
        org_id=organization.id,
        report_type="lead_sources",
        from_date=report_date,
        to_date=report_date,
        lead_source="website",
    )
    assert report.metrics == {
        "lead_count": 2,
        "enrolled_count": 1,
        "conversion_rate": 50,
    }


def test_mongodb_ai_draft_listing_and_retention_inputs_are_org_scoped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = mongomock.MongoClient(tz_aware=True)
    monkeypatch.setattr(
        "app.repositories.mongo_store.MongoClient",
        lambda *_args, **_kwargs: client,
    )
    store = MongoStore(mongodb_url="mongodb://test", database_name="ai_test")
    owner, organization = store.create_user_with_organization(
        name="AI Owner",
        email="mongo-ai@example.com",
        hashed_password="hashed",
        organization_name="AI Academy",
    )
    _, other_organization = store.create_user_with_organization(
        name="Other Owner",
        email="mongo-ai-other@example.com",
        hashed_password="hashed",
        organization_name="Other AI Academy",
    )
    now = datetime.now(timezone.utc)
    for draft_id, org_id, draft_status in (
        ("draft-approved", organization.id, "approved"),
        ("draft-pending", organization.id, "draft"),
        ("draft-other-org", other_organization.id, "approved"),
    ):
        store._ai_drafts_by_id[draft_id] = AIDraftRecord(
            id=draft_id,
            organization_id=org_id,
            kind="follow_up",
            lead_id="lead-1",
            recipient_email="parent@example.com",
            subject="Follow up",
            body="Draft body",
            status=draft_status,
            created_by=owner.id,
            created_at=now,
        )

    drafts = store.list_ai_drafts_for_org(
        org_id=organization.id,
        status_filter="approved",
    )
    assert [draft.id for draft in drafts] == ["draft-approved"]

    student = StudentRecord(
        id="student-1",
        organization_id=organization.id,
        lead_id="lead-1",
        contact_id="contact-1",
        student_name="AI Student",
        grade="Grade 8",
        subject="Mathematics",
        enrolled_at=now,
        created_at=now,
        updated_at=now,
    )
    other_student = student.model_copy(
        update={
            "id": "student-other",
            "organization_id": other_organization.id,
            "lead_id": "other-lead",
        }
    )
    store._students_by_id[student.id] = student
    store._students_by_id[other_student.id] = other_student

    today = now.date()
    for offset, attendance_status in enumerate(
        ("Absent", "Absent", "Absent", "Present")
    ):
        session_id = f"session-{offset}"
        session_date = today - timedelta(days=offset)
        store._attendance_sessions_by_id[session_id] = AttendanceSessionRecord(
            id=session_id,
            organization_id=organization.id,
            batch_id="batch-1",
            session_date=session_date,
            created_by=owner.id,
            created_at=now,
        )
        store._attendance_entries_by_id[f"entry-{offset}"] = AttendanceEntryRecord(
            id=f"entry-{offset}",
            organization_id=organization.id,
            session_id=session_id,
            batch_id="batch-1",
            student_id=student.id,
            status=attendance_status,
            marked_by=owner.id,
            marked_at=now,
        )

    for offset, percentage in enumerate((35, 40)):
        test_id = f"test-{offset}"
        store._tests_by_id[test_id] = AcademicTestRecord(
            id=test_id,
            organization_id=organization.id,
            batch_id="batch-1",
            title=f"Assessment {offset}",
            test_date=today - timedelta(days=offset),
            max_marks=100,
            assigned_by=owner.id,
            created_at=now,
            updated_at=now,
        )
        store._test_results_by_id[f"result-{offset}"] = AcademicTestResultRecord(
            id=f"result-{offset}",
            organization_id=organization.id,
            test_id=test_id,
            batch_id="batch-1",
            student_id=student.id,
            marks=percentage,
            percentage=percentage,
            recorded_by=owner.id,
            recorded_at=now,
            updated_at=now,
        )
    store._attendance_sessions_by_id["other-session"] = AttendanceSessionRecord(
        id="other-session",
        organization_id=other_organization.id,
        batch_id="other-batch",
        session_date=today,
        created_by=owner.id,
        created_at=now,
    )
    store._attendance_entries_by_id["other-entry"] = AttendanceEntryRecord(
        id="other-entry",
        organization_id=other_organization.id,
        session_id="other-session",
        batch_id="other-batch",
        student_id=other_student.id,
        status="Present",
        marked_by=owner.id,
        marked_at=now,
    )

    data = store.get_retention_student_data(
        org_id=organization.id,
        student_ids=[student.id],
        from_date=today - timedelta(days=59),
        to_date=today,
    )
    attendance, performance = data[student.id]
    assert len(attendance) == 4
    assert [point.percentage for point in performance] == [40, 35]
