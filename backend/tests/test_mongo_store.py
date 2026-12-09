from datetime import date, datetime, timezone

import mongomock
import pytest

from app.core.exceptions import ConflictError
from app.repositories.mongo_store import MongoStore
from app.schemas.batch import BatchCreateRequest
from app.schemas.contact import ContactCreateRequest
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
