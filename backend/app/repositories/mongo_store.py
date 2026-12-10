import json
import threading
from collections.abc import Iterator, MutableMapping, MutableSet
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Generic, TypeVar

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError
from pymongo import ReturnDocument

from app.core.exceptions import ConflictError
from app.repositories.store import InMemoryStore
from app.schemas.ai import (
    AIDraftRecord,
    AIUsageRecord,
    AgentMessageRecord,
    AgentSessionRecord,
    LeadScoreRecord,
    RetentionInsightRecord,
)
from app.schemas.academic import PerformancePoint, TestRecord, TestResultRecord
from app.schemas.activity import ActivityRecord
from app.schemas.attendance import AttendanceEntryRecord, AttendanceSessionRecord
from app.schemas.auth import UserRecord
from app.schemas.batch import BatchRecord
from app.schemas.contact import ContactRecord
from app.schemas.fee import FeeRecord, PaymentRecord
from app.schemas.lead import LeadRecord, LeadSource
from app.schemas.organization import OrganizationRecord
from app.schemas.notifications import EmailDeliveryRecord, NotificationRecord, ReminderRecord
from app.schemas.student import StudentRecord
from app.schemas.trial import TrialRecord

RecordT = TypeVar("RecordT")
KeyT = TypeVar("KeyT")
ValueT = TypeVar("ValueT")


def _mongo_key(key: Any) -> str:
    if isinstance(key, str):
        return key
    return json.dumps(key, separators=(",", ":"), ensure_ascii=True)


def _bson_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=timezone.utc)
    if isinstance(value, dict):
        return {key: _bson_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_bson_value(item) for item in value]
    return value


class MongoRecordMap(MutableMapping[str, RecordT], Generic[RecordT]):
    def __init__(self, collection: Collection, record_type: type[RecordT]) -> None:
        self.collection = collection
        self.record_type = record_type

    def __getitem__(self, key: str) -> RecordT:
        document = self.collection.find_one({"_id": key})
        if document is None:
            raise KeyError(key)
        document["id"] = document.pop("_id")
        return self.record_type.model_validate(document)

    def __setitem__(self, key: str, value: RecordT) -> None:
        document = _bson_value(value.model_dump(mode="python"))
        document.pop("id", None)
        try:
            if self.record_type is BatchRecord:
                self.collection.update_one(
                    {"_id": key},
                    {"$set": document},
                    upsert=True,
                )
            else:
                self.collection.replace_one(
                    {"_id": key},
                    {"_id": key, **document},
                    upsert=True,
                )
        except DuplicateKeyError as exc:
            if self.record_type is UserRecord:
                raise ConflictError("An account with this email already exists.") from exc
            if self.record_type is AttendanceEntryRecord:
                raise ConflictError(
                    "Attendance has already been recorded for this student in this session."
                ) from exc
            if self.record_type is TestResultRecord:
                raise ConflictError(
                    "A result has already been recorded for this student."
                ) from exc
            raise

    def __delitem__(self, key: str) -> None:
        result = self.collection.delete_one({"_id": key})
        if result.deleted_count == 0:
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        for document in self.collection.find({}, {"_id": 1}):
            yield document["_id"]

    def __len__(self) -> int:
        return self.collection.count_documents({})

    def values(self) -> list[RecordT]:
        records = []
        for document in self.collection.find({}):
            document["id"] = document.pop("_id")
            records.append(self.record_type.model_validate(document))
        return records

    def items(self) -> list[tuple[str, RecordT]]:
        return [(record.id, record) for record in self.values()]

    def find_where(self, filters: dict[str, Any]) -> list[RecordT]:
        """Fetch only the documents matching equality filters."""
        query = {
            ("_id" if field == "id" else field): _bson_value(value)
            for field, value in filters.items()
        }
        records = []
        for document in self.collection.find(query):
            document["id"] = document.pop("_id")
            records.append(self.record_type.model_validate(document))
        return records

    def clear(self) -> None:
        self.collection.delete_many({})


class MongoValueMap(MutableMapping[KeyT, ValueT], Generic[KeyT, ValueT]):
    def __init__(self, collection: Collection) -> None:
        self.collection = collection

    def __getitem__(self, key: KeyT) -> ValueT:
        document = self.collection.find_one({"_id": _mongo_key(key)})
        if document is None:
            raise KeyError(key)
        return document["value"]

    def __setitem__(self, key: KeyT, value: ValueT) -> None:
        self.collection.replace_one(
            {"_id": _mongo_key(key)},
            {"_id": _mongo_key(key), "value": value},
            upsert=True,
        )

    def __delitem__(self, key: KeyT) -> None:
        result = self.collection.delete_one({"_id": _mongo_key(key)})
        if result.deleted_count == 0:
            raise KeyError(key)

    def __iter__(self) -> Iterator[KeyT]:
        for document in self.collection.find({}, {"_id": 1}):
            serialized_key = document["_id"]
            key = (
                tuple(json.loads(serialized_key))
                if serialized_key.startswith("[")
                else serialized_key
            )
            yield key

    def __len__(self) -> int:
        return self.collection.count_documents({})

    def __contains__(self, key: object) -> bool:
        return self.collection.find_one({"_id": _mongo_key(key)}) is not None

    def clear(self) -> None:
        self.collection.delete_many({})


class MongoSet(MutableSet[str]):
    def __init__(self, collection: Collection, batch_id: str) -> None:
        self.collection = collection
        self.batch_id = batch_id

    def __contains__(self, value: object) -> bool:
        batch = self.collection.find_one(
            {"_id": self.batch_id, "student_ids": value},
            {"_id": 1},
        )
        return batch is not None

    def __iter__(self) -> Iterator[str]:
        batch = self.collection.find_one({"_id": self.batch_id}, {"student_ids": 1})
        if batch is not None:
            yield from batch.get("student_ids", [])

    def __len__(self) -> int:
        batch = self.collection.find_one({"_id": self.batch_id}, {"student_ids": 1})
        return len(batch.get("student_ids", [])) if batch is not None else 0

    def add(self, value: str) -> None:
        result = self.collection.update_one(
            {
                "_id": self.batch_id,
                "student_ids": {"$ne": value},
                "$expr": {
                    "$lt": [
                        {"$size": {"$ifNull": ["$student_ids", []]}},
                        "$capacity",
                    ]
                },
            },
            {"$addToSet": {"student_ids": value}},
        )
        if result.modified_count == 0:
            raise ConflictError("Batch capacity has been reached or the student is already assigned.")

    def discard(self, value: str) -> None:
        self.collection.update_one(
            {"_id": self.batch_id},
            {"$pull": {"student_ids": value}},
        )

    def remove(self, value: str) -> None:
        if value not in self:
            raise KeyError(value)
        self.discard(value)


class MongoRosterMap(MutableMapping[str, MongoSet]):
    def __init__(self, batches: Collection) -> None:
        self.batches = batches

    def __getitem__(self, batch_id: str) -> MongoSet:
        if self.batches.find_one({"_id": batch_id}, {"_id": 1}) is None:
            raise KeyError(batch_id)
        return MongoSet(self.batches, batch_id)

    def __setitem__(self, batch_id: str, student_ids: MongoSet | set[str]) -> None:
        self.batches.update_one(
            {"_id": batch_id},
            {"$set": {"student_ids": list(student_ids)}},
        )

    def __delitem__(self, batch_id: str) -> None:
        result = self.batches.update_one(
            {"_id": batch_id},
            {"$unset": {"student_ids": ""}},
        )
        if result.matched_count == 0:
            raise KeyError(batch_id)

    def __iter__(self) -> Iterator[str]:
        for batch_id in self.batches.distinct("_id"):
            yield batch_id

    def __len__(self) -> int:
        return self.batches.count_documents({})

    def pop(self, batch_id: str, default: Any = None) -> set[str] | Any:
        batch = self.batches.find_one({"_id": batch_id}, {"student_ids": 1})
        if batch is None:
            return default
        return set(batch.get("student_ids", []))

    def clear(self) -> None:
        self.batches.update_many({}, {"$unset": {"student_ids": ""}})


class MongoRevokedTokenSet(MutableSet[str]):
    def __init__(self, collection: Collection) -> None:
        self.collection = collection

    def __contains__(self, value: object) -> bool:
        return self.collection.find_one({"_id": value}, {"_id": 1}) is not None

    def __iter__(self) -> Iterator[str]:
        for document in self.collection.find({}, {"_id": 1}):
            yield document["_id"]

    def __len__(self) -> int:
        return self.collection.count_documents({})

    def add(self, value: str) -> None:
        self.collection.update_one(
            {"_id": value}, {"$setOnInsert": {"revoked": True}}, upsert=True
        )

    def discard(self, value: str) -> None:
        self.collection.delete_one({"_id": value})

    def clear(self) -> None:
        self.collection.delete_many({})


class MongoStore(InMemoryStore):
    """Persistent store backed by organization-scoped MongoDB collections."""

    def __init__(self, *, mongodb_url: str, database_name: str) -> None:
        self.client = MongoClient(mongodb_url, appname="Mentora", tz_aware=True)
        self._fee_lock = threading.RLock()
        self._ai_lock = threading.RLock()
        database = self.client[database_name]
        self._users_by_id = MongoRecordMap(database["users"], UserRecord)
        self._user_ids_by_email = MongoValueMap(database["user_email_index"])
        self._orgs_by_id = MongoRecordMap(database["organizations"], OrganizationRecord)
        self._revoked_jtis = MongoRevokedTokenSet(database["revoked_tokens"])
        self._contacts_by_id = MongoRecordMap(database["contacts"], ContactRecord)
        self._leads_by_id = MongoRecordMap(database["leads"], LeadRecord)
        self._activities_by_id = MongoRecordMap(database["activities"], ActivityRecord)
        self._trials_by_id = MongoRecordMap(database["trials"], TrialRecord)
        self._students_by_id = MongoRecordMap(database["students"], StudentRecord)
        self._student_ids_by_lead_id = MongoValueMap(database["student_lead_index"])
        self._batches_by_id = MongoRecordMap(database["batches"], BatchRecord)
        self._batch_student_ids = MongoRosterMap(database["batches"])
        self._attendance_sessions_by_id = MongoRecordMap(
            database["attendance_sessions"], AttendanceSessionRecord
        )
        self._attendance_entries_by_id = MongoRecordMap(
            database["attendance_entries"], AttendanceEntryRecord
        )
        self._attendance_entry_ids_by_session_student = MongoValueMap(
            database["attendance_session_student_index"]
        )
        self._tests_by_id = MongoRecordMap(database["tests"], TestRecord)
        self._test_results_by_id = MongoRecordMap(
            database["test_results"], TestResultRecord
        )
        self._test_result_ids_by_test_student = MongoValueMap(
            database["test_student_index"]
        )
        self._fees_by_id = MongoRecordMap(database["fees"], FeeRecord)
        self._payments_by_id = MongoRecordMap(database["payments"], PaymentRecord)
        self._notifications_by_id = MongoRecordMap(
            database["notifications"], NotificationRecord
        )
        self._reminders_by_id = MongoRecordMap(database["reminders"], ReminderRecord)
        self._email_deliveries_by_id = MongoRecordMap(
            database["email_deliveries"], EmailDeliveryRecord
        )
        self._notification_lock = threading.RLock()
        self._ai_scores_by_id = MongoRecordMap(
            database["ai_lead_scores"], LeadScoreRecord
        )
        self._ai_drafts_by_id = MongoRecordMap(database["ai_email_drafts"], AIDraftRecord)
        self._ai_retention_insights_by_id = MongoRecordMap(
            database["ai_retention_insights"], RetentionInsightRecord
        )
        self._ai_usage_by_id = MongoRecordMap(database["ai_usage"], AIUsageRecord)
        self._agent_sessions_by_id = MongoRecordMap(
            database["agent_sessions"], AgentSessionRecord
        )
        self._agent_messages_by_id = MongoRecordMap(
            database["agent_messages"], AgentMessageRecord
        )

        self._users_by_id.collection.create_index("email", unique=True)
        for collection_name in (
            "contacts",
            "leads",
            "activities",
            "trials",
            "students",
            "batches",
            "attendance_sessions",
            "attendance_entries",
            "tests",
            "test_results",
            "fees",
            "payments",
            "notifications",
            "reminders",
            "email_deliveries",
            "ai_lead_scores",
            "ai_email_drafts",
            "ai_retention_insights",
            "ai_usage",
            "agent_sessions",
            "agent_messages",
        ):
            database[collection_name].create_index("organization_id")
        for collection_name, resource_field in (
            ("ai_lead_scores", "lead_id"),
            ("ai_email_drafts", "lead_id"),
            ("ai_email_drafts", "student_id"),
            ("ai_retention_insights", "student_id"),
        ):
            database[collection_name].create_index(
                [("organization_id", 1), (resource_field, 1)]
            )
        for collection_name, date_field in (
            ("ai_lead_scores", "created_at"),
            ("ai_email_drafts", "created_at"),
            ("ai_retention_insights", "generated_at"),
            ("ai_usage", "requested_at"),
            ("attendance_sessions", "session_date"),
            ("tests", "test_date"),
        ):
            database[collection_name].create_index(
                [("organization_id", 1), (date_field, -1)]
            )
        for resource_field in ("lead_id", "student_id", "status"):
            database["ai_email_drafts"].create_index(
                [
                    ("organization_id", 1),
                    (resource_field, 1),
                    ("created_at", -1),
                ]
            )
        database["attendance_entries"].create_index(
            [("session_id", 1), ("student_id", 1)], unique=True
        )
        database["test_results"].create_index(
            [("test_id", 1), ("student_id", 1)], unique=True
        )
        database["test_results"].create_index(
            [("organization_id", 1), ("test_id", 1)]
        )
        database["attendance_entries"].create_index(
            [("organization_id", 1), ("session_id", 1)]
        )
        database["payments"].create_index("receipt_number", unique=True)
        database["payments"].create_index(
            [("organization_id", 1), ("reverses_payment_id", 1)]
        )
        database["payments"].create_index("fee_id")
        for collection_name, resource_field in (
            ("leads", "contact_id"),
            ("activities", "contact_id"),
            ("activities", "lead_id"),
            ("trials", "lead_id"),
            ("attendance_sessions", "batch_id"),
            ("tests", "batch_id"),
            ("test_results", "student_id"),
            ("agent_sessions", "user_id"),
        ):
            database[collection_name].create_index(
                [("organization_id", 1), (resource_field, 1)]
            )
        database["agent_messages"].create_index(
            [("session_id", 1), ("created_at", 1)]
        )
        database["payments"].create_index(
            [("organization_id", 1), ("fee_id", 1), ("record_type", 1)]
        )
        database["notifications"].create_index(
            [("organization_id", 1), ("user_id", 1), ("created_at", -1)]
        )
        database["notifications"].create_index(
            [("organization_id", 1), ("user_id", 1), ("is_read", 1)]
        )
        database["notifications"].create_index(
            [("organization_id", 1), ("user_id", 1), ("dedupe_key", 1)],
            unique=True,
            partialFilterExpression={"dedupe_key": {"$type": "string"}},
        )
        database["reminders"].create_index(
            [("organization_id", 1), ("idempotency_key", 1)], unique=True
        )
        database["reminders"].create_index(
            [("status", 1), ("scheduled_at", 1), ("locked_until", 1)]
        )
        database["email_deliveries"].create_index(
            [("organization_id", 1), ("idempotency_key", 1)], unique=True
        )
        database["payments"].create_index(
            [("organization_id", 1), ("fee_id", 1), ("payment_date", 1)]
        )
        database["payments"].create_index(
            [("organization_id", 1), ("idempotency_key", 1)],
            unique=True,
            partialFilterExpression={"idempotency_key": {"$type": "string"}},
        )
        for collection_name, date_field in (
            ("leads", "created_at"),
            ("activities", "created_at"),
            ("trials", "scheduled_date"),
            ("attendance_sessions", "session_date"),
            ("tests", "test_date"),
            ("payments", "payment_date"),
        ):
            database[collection_name].create_index(
                [("organization_id", 1), (date_field, 1)]
            )

    def record_ai_usage(self, record: AIUsageRecord) -> AIUsageRecord:
        self._ai_usage_by_id[record.id] = record
        return record

    def claim_ai_draft_for_sending(
        self, *, draft_id: str, org_id: str
    ) -> AIDraftRecord:
        result = self._ai_drafts_by_id.collection.update_one(
            {
                "_id": draft_id,
                "organization_id": org_id,
                "status": "approved",
            },
            {"$set": {"status": "sending"}},
        )
        if result.modified_count == 0:
            self.get_ai_draft_for_org(draft_id=draft_id, org_id=org_id)
            raise ConflictError("Only an approved email draft can be sent.")
        return self.get_ai_draft_for_org(draft_id=draft_id, org_id=org_id)

    def list_ai_drafts_for_org(
        self,
        *,
        org_id: str,
        lead_id: str | None = None,
        student_id: str | None = None,
        status_filter: str | None = None,
        limit: int = 50,
    ) -> list[AIDraftRecord]:
        if lead_id:
            self.get_lead_for_org(lead_id=lead_id, org_id=org_id)
        if student_id:
            self.get_student_public_for_org(student_id=student_id, org_id=org_id)
        query: dict[str, Any] = {"organization_id": org_id}
        if lead_id:
            query["lead_id"] = lead_id
        if student_id:
            query["student_id"] = student_id
        if status_filter:
            query["status"] = status_filter
        documents = (
            self._ai_drafts_by_id.collection.find(query)
            .sort("created_at", -1)
            .limit(limit)
        )
        records = []
        for document in documents:
            document["id"] = document.pop("_id")
            records.append(AIDraftRecord.model_validate(document))
        return records

    def list_ai_retention_insights_for_org(
        self, *, org_id: str, limit: int = 100
    ) -> list[RetentionInsightRecord]:
        documents = self._ai_retention_insights_by_id.collection.find(
            {"organization_id": org_id}
        ).sort("generated_at", -1).limit(limit)
        records = []
        for document in documents:
            document["id"] = document.pop("_id")
            records.append(RetentionInsightRecord.model_validate(document))
        return records

    def get_retention_student_data(
        self,
        *,
        org_id: str,
        student_ids: list[str],
        from_date: date,
        to_date: date,
    ) -> dict[str, tuple[list[tuple[date, str]], list[PerformancePoint]]]:
        student_ids = list(dict.fromkeys(student_ids))
        result: dict[str, tuple[list[tuple[date, str]], list[PerformancePoint]]] = {
            student_id: ([], []) for student_id in student_ids
        }
        if not student_ids:
            return result
        date_filter = {
            "$gte": _bson_value(from_date),
            "$lte": _bson_value(to_date),
        }
        sessions = list(
            self._attendance_sessions_by_id.collection.find(
                {
                    "organization_id": org_id,
                    "session_date": date_filter,
                },
                {"session_date": 1},
            )
        )
        session_dates = {
            session["_id"]: session["session_date"].date()
            for session in sessions
        }
        attendance: dict[str, list[tuple[date, str]]] = {
            student_id: [] for student_id in student_ids
        }
        if session_dates:
            entries = self._attendance_entries_by_id.collection.find(
                {
                    "organization_id": org_id,
                    "student_id": {"$in": student_ids},
                    "session_id": {"$in": list(session_dates)},
                },
                {"student_id": 1, "session_id": 1, "status": 1},
            )
            for entry in entries:
                session_date = session_dates.get(entry["session_id"])
                if session_date is not None:
                    attendance[entry["student_id"]].append(
                        (session_date, entry["status"])
                    )

        tests = list(
            self._tests_by_id.collection.find(
                {"organization_id": org_id, "test_date": date_filter},
                {"title": 1, "test_date": 1, "max_marks": 1},
            )
        )
        test_by_id = {test["_id"]: test for test in tests}
        performance: dict[
            str, list[tuple[date, datetime, PerformancePoint]]
        ] = {student_id: [] for student_id in student_ids}
        if test_by_id:
            results = self._test_results_by_id.collection.find(
                {
                    "organization_id": org_id,
                    "student_id": {"$in": student_ids},
                    "test_id": {"$in": list(test_by_id)},
                },
                {
                    "student_id": 1,
                    "test_id": 1,
                    "marks": 1,
                    "percentage": 1,
                    "recorded_at": 1,
                },
            )
            for result_document in results:
                test = test_by_id.get(result_document["test_id"])
                if test is None:
                    continue
                test_date = test["test_date"].date()
                performance[result_document["student_id"]].append(
                    (
                        test_date,
                        result_document["recorded_at"],
                        PerformancePoint(
                            test_id=result_document["test_id"],
                            test_title=test["title"],
                            test_date=test_date,
                            marks=result_document["marks"],
                            max_marks=test["max_marks"],
                            percentage=result_document["percentage"],
                        ),
                    )
                )
        for student_id in student_ids:
            ordered_performance = sorted(
                performance[student_id],
                key=lambda item: (item[0], item[1]),
            )
            result[student_id] = (
                sorted(attendance[student_id], reverse=True),
                [item[2] for item in ordered_performance[-6:]],
            )
        return result

    def _analytics_records(
        self,
        records: Any,
        *,
        org_id: str,
        date_field: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[Any]:
        query: dict[str, Any] = {"organization_id": org_id}
        if date_field and (from_date or to_date):
            date_range: dict[str, datetime] = {}
            if from_date:
                date_range["$gte"] = datetime.combine(
                    from_date, time.min, tzinfo=timezone.utc
                )
            if to_date:
                date_range["$lt"] = datetime.combine(
                    to_date + timedelta(days=1), time.min, tzinfo=timezone.utc
                )
            query[date_field] = date_range
        result = []
        for document in records.collection.find(query):
            document["id"] = document.pop("_id")
            result.append(records.record_type.model_validate(document))
        return result

    @staticmethod
    def _records_matching(records: Any, query: dict[str, Any]) -> list[Any]:
        result = []
        for document in records.collection.find(query):
            document["id"] = document.pop("_id")
            result.append(records.record_type.model_validate(document))
        return result

    def _attendance_entries_for_sessions(
        self, *, org_id: str, session_ids: set[str]
    ) -> list[AttendanceEntryRecord]:
        if not session_ids:
            return []
        return self._records_matching(
            self._attendance_entries_by_id,
            {"organization_id": org_id, "session_id": {"$in": list(session_ids)}},
        )

    def _payments_for_fees(
        self,
        *,
        org_id: str,
        fee_ids: set[str],
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> list[PaymentRecord]:
        if not fee_ids:
            return []
        query: dict[str, Any] = {
            "organization_id": org_id,
            "fee_id": {"$in": list(fee_ids)},
        }
        date_range: dict[str, datetime] = {}
        if from_date:
            date_range["$gte"] = datetime.combine(
                from_date, time.min, tzinfo=timezone.utc
            )
        if to_date:
            date_range["$lt"] = datetime.combine(
                to_date + timedelta(days=1), time.min, tzinfo=timezone.utc
            )
        if date_range:
            query["payment_date"] = date_range
        return self._records_matching(self._payments_by_id, query)

    def _test_results_for_tests(
        self, *, org_id: str, test_ids: set[str]
    ) -> list[TestResultRecord]:
        if not test_ids:
            return []
        return self._records_matching(
            self._test_results_by_id,
            {"organization_id": org_id, "test_id": {"$in": list(test_ids)}},
        )

    def _lead_source_aggregates(
        self,
        *,
        org_id: str,
        from_date: date | None,
        to_date: date | None,
        subject: str | None,
        preferred_batch: str | None,
        batch_lead_ids: set[str] | None,
        lead_source: LeadSource | None,
    ) -> dict[str, tuple[int, int]]:
        match: dict[str, Any] = {"organization_id": org_id}
        created_range: dict[str, datetime] = {}
        if from_date:
            created_range["$gte"] = datetime.combine(
                from_date, time.min, tzinfo=timezone.utc
            )
        if to_date:
            created_range["$lt"] = datetime.combine(
                to_date + timedelta(days=1), time.min, tzinfo=timezone.utc
            )
        if created_range:
            match["created_at"] = created_range
        if preferred_batch and batch_lead_ids:
            match["$or"] = [
                {"preferred_batch": preferred_batch},
                {"_id": {"$in": list(batch_lead_ids)}},
            ]
        elif preferred_batch:
            match["preferred_batch"] = preferred_batch
        if lead_source:
            match["source"] = lead_source
        pipeline: list[dict[str, Any]] = [{"$match": match}]
        if subject:
            pipeline.append(
                {
                    "$match": {
                        "$expr": {
                            "$eq": [
                                {"$toLower": "$subject"},
                                subject.casefold(),
                            ]
                        }
                    }
                }
            )
        pipeline.append(
            {
                "$group": {
                    "_id": "$source",
                    "lead_count": {"$sum": 1},
                    "enrolled_count": {
                        "$sum": {
                            "$cond": [{"$eq": ["$stage", "Enrolled"]}, 1, 0]
                        }
                    },
                }
            }
        )
        return {
            row["_id"]: (row["lead_count"], row["enrolled_count"])
            for row in self._leads_by_id.collection.aggregate(pipeline)
            if row.get("_id") is not None
        }

    def _aggregate_fee_payment_totals(
        self, *, org_id: str, from_date: date | None = None, to_date: date | None = None
    ) -> dict[str, float]:
        match: dict[str, Any] = {"organization_id": org_id}
        payment_range: dict[str, datetime] = {}
        if from_date:
            payment_range["$gte"] = datetime.combine(
                from_date, time.min, tzinfo=timezone.utc
            )
        if to_date:
            payment_range["$lt"] = datetime.combine(
                to_date + timedelta(days=1), time.min, tzinfo=timezone.utc
            )
        if payment_range:
            match["payment_date"] = payment_range
        pipeline = [
            {"$match": match},
            {
                "$group": {
                    "_id": "$fee_id",
                    "net_amount": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$record_type", "payment"]},
                                "$amount",
                                {"$multiply": ["$amount", -1]},
                            ]
                        }
                    },
                }
            },
        ]
        return {
            row["_id"]: round(float(row["net_amount"]), 2)
            for row in self._payments_by_id.collection.aggregate(pipeline)
            if row.get("_id") is not None
        }

    def _reversed_payment_ids(self, *, org_id: str, fee_ids: set[str]) -> set[str]:
        if not fee_ids:
            return set()
        return {
            payment_id
            for payment_id in self._payments_by_id.collection.distinct(
                "reverses_payment_id",
                {
                    "organization_id": org_id,
                    "fee_id": {"$in": list(fee_ids)},
                    "record_type": "reversal",
                },
            )
            if payment_id is not None
        }

    def _persist_fee_payment(self, fee: FeeRecord, payment: PaymentRecord) -> None:
        previous_fee = self._fees_by_id[fee.id]
        fee_document = _bson_value(fee.model_dump(mode="python"))
        fee_document.pop("id", None)
        payment_document = _bson_value(payment.model_dump(mode="python"))
        payment_document.pop("id", None)

        try:
            with self.client.start_session() as session:
                with session.start_transaction():
                    updated = self._fees_by_id.collection.update_one(
                        {
                            "_id": fee.id,
                            "organization_id": fee.organization_id,
                            "total_paid": previous_fee.total_paid,
                        },
                        {"$set": fee_document},
                        session=session,
                    )
                    if updated.matched_count != 1:
                        raise ConflictError(
                            "Fee balance changed while recording the payment. Please retry."
                        )
                    self._payments_by_id.collection.insert_one(
                        {"_id": payment.id, **payment_document},
                        session=session,
                    )
        except DuplicateKeyError as exc:
            if payment.idempotency_key:
                raise ConflictError(
                    "This payment request has already been recorded."
                ) from exc
            raise ConflictError(
                "A payment receipt with this number already exists."
            ) from exc

    def list_notifications(
        self, *, org_id: str, user_id: str, unread_only: bool = False
    ) -> list[NotificationRecord]:
        query: dict[str, Any] = {"organization_id": org_id, "user_id": user_id}
        if unread_only:
            query["is_read"] = False
        results = []
        for document in self._notifications_by_id.collection.find(query).sort(
            "created_at", -1
        ):
            document["id"] = document.pop("_id")
            results.append(NotificationRecord.model_validate(document))
        return results

    def create_notification(self, record: NotificationRecord) -> NotificationRecord:
        document = _bson_value(record.model_dump(mode="python"))
        document.pop("id", None)
        if record.dedupe_key:
            self._notifications_by_id.collection.update_one(
                {
                    "organization_id": record.organization_id,
                    "user_id": record.user_id,
                    "dedupe_key": record.dedupe_key,
                },
                {"$setOnInsert": {"_id": record.id, **document}},
                upsert=True,
            )
            saved = self._notifications_by_id.collection.find_one(
                {
                    "organization_id": record.organization_id,
                    "user_id": record.user_id,
                    "dedupe_key": record.dedupe_key,
                }
            )
        else:
            self._notifications_by_id.collection.insert_one(
                {"_id": record.id, **document}
            )
            saved = {"_id": record.id, **document}
        if saved is None:
            raise RuntimeError("Notification was not persisted.")
        saved["id"] = saved.pop("_id")
        return NotificationRecord.model_validate(saved)

    def unread_notification_count(self, *, org_id: str, user_id: str) -> int:
        return self._notifications_by_id.collection.count_documents(
            {"organization_id": org_id, "user_id": user_id, "is_read": False}
        )

    def mark_notification_read(
        self, *, notification_id: str, org_id: str, user_id: str
    ) -> NotificationRecord:
        now = datetime.now(timezone.utc)
        document = self._notifications_by_id.collection.find_one_and_update(
            {
                        "_id": notification_id,
                        "organization_id": org_id,
                        "user_id": user_id,
            },
            {"$set": {"is_read": True, "read_at": now}},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            from app.core.exceptions import NotFoundError

            raise NotFoundError("Notification not found.")
        document["id"] = document.pop("_id")
        return NotificationRecord.model_validate(document)

    def mark_all_notifications_read(self, *, org_id: str, user_id: str) -> int:
        result = self._notifications_by_id.collection.update_many(
            {"organization_id": org_id, "user_id": user_id, "is_read": False},
            {"$set": {"is_read": True, "read_at": datetime.now(timezone.utc)}},
        )
        return result.modified_count

    def agent_session_ids_with_messages(self, *, org_id: str, user_id: str) -> set[str]:
        return set(
            self._agent_messages_by_id.collection.distinct(
                "session_id", {"organization_id": org_id, "user_id": user_id}
            )
        )

    def save_reminder(self, record: ReminderRecord) -> ReminderRecord:
        document = _bson_value(record.model_dump(mode="python"))
        document.pop("id", None)
        self._reminders_by_id.collection.update_one(
            {
                        "organization_id": record.organization_id,
                        "idempotency_key": record.idempotency_key,
            },
            {"$setOnInsert": {"_id": record.id, **document}},
            upsert=True,
        )
        saved = self._reminders_by_id.collection.find_one(
            {
                        "organization_id": record.organization_id,
                        "idempotency_key": record.idempotency_key,
            }
        )
        if saved is None:
            raise RuntimeError("Reminder was not persisted.")
        saved["id"] = saved.pop("_id")
        return ReminderRecord.model_validate(saved)

    def get_reminder(self, reminder_id: str) -> ReminderRecord | None:
        try:
            return self._reminders_by_id[reminder_id]
        except KeyError:
            return None

    def list_reminders(self, *, org_id: str, user_id: str) -> list[ReminderRecord]:
        records = []
        for document in self._reminders_by_id.collection.find(
            {"organization_id": org_id, "user_id": user_id}
        ).sort("scheduled_at", -1):
            document["id"] = document.pop("_id")
            records.append(ReminderRecord.model_validate(document))
        return records

    def list_pending_reminders(
        self, *, now: datetime, limit: int = 500, org_id: str | None = None
    ) -> list[ReminderRecord]:
        scope = {"organization_id": org_id} if org_id is not None else {}
        query = {
            **scope,
            "$or": [
                {"status": "pending", "scheduled_at": {"$lte": now}},
                {
                    "status": "sending",
                    "locked_until": {"$lte": now},
                },
            ]
        }
        results = []
        for document in self._reminders_by_id.collection.find(query).sort(
            "scheduled_at", 1
        ).limit(limit):
            document["id"] = document.pop("_id")
            results.append(ReminderRecord.model_validate(document))
        return results

    def claim_reminder(
        self, *, reminder_id: str, now: datetime, lease_seconds: int = 300
    ) -> ReminderRecord | None:
        document = self._reminders_by_id.collection.find_one_and_update(
            {
                        "_id": reminder_id,
                        "$or": [
                            {"status": "pending"},
                            {
                                "status": "sending",
                                "$or": [
                                    {"locked_until": {"$lte": now}},
                                    {"locked_until": None},
                                ],
                            },
                        ],
            },
            {
                        "$set": {
                            "status": "sending",
                            "locked_until": now + timedelta(seconds=lease_seconds),
                            "updated_at": now,
                        },
                        "$inc": {"attempt_count": 1},
            },
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            return None
        document["id"] = document.pop("_id")
        return ReminderRecord.model_validate(document)

    def update_reminder(self, record: ReminderRecord) -> ReminderRecord:
        self._reminders_by_id[record.id] = record
        return record

    def cancel_trial_followups(
        self, *, org_id: str, lead_id: str, except_key: str | None = None
    ) -> None:
        trial_ids = self._trials_by_id.collection.distinct(
            "_id", {"organization_id": org_id, "lead_id": lead_id}
        )
        self._reminders_by_id.collection.update_many(
            {
                        "organization_id": org_id,
                        "kind": "trial",
                        "trial_id": {"$in": trial_ids},
                        "status": "pending",
                        **(
                            {"idempotency_key": {"$ne": except_key}}
                            if except_key is not None
                            else {}
                        ),
            },
            {
                        "$set": {
                            "status": "cancelled",
                            "updated_at": datetime.now(timezone.utc),
                        }
            },
        )

    def save_email_delivery(self, record: EmailDeliveryRecord) -> EmailDeliveryRecord:
        document = _bson_value(record.model_dump(mode="python"))
        document.pop("id", None)
        self._email_deliveries_by_id.collection.update_one(
            {
                        "organization_id": record.organization_id,
                        "idempotency_key": record.idempotency_key,
            },
            {"$setOnInsert": {"_id": record.id, **document}},
            upsert=True,
        )
        saved = self._email_deliveries_by_id.collection.find_one(
            {
                        "organization_id": record.organization_id,
                        "idempotency_key": record.idempotency_key,
            }
        )
        if saved is None:
            raise RuntimeError("Email delivery record was not persisted.")
        saved["id"] = saved.pop("_id")
        return EmailDeliveryRecord.model_validate(saved)

    def update_email_delivery(self, record: EmailDeliveryRecord) -> EmailDeliveryRecord:
        self._email_deliveries_by_id[record.id] = record
        return record

    def get_email_delivery(
        self, *, org_id: str, idempotency_key: str
    ) -> EmailDeliveryRecord | None:
        document = self._email_deliveries_by_id.collection.find_one(
            {"organization_id": org_id, "idempotency_key": idempotency_key}
        )
        if document is None:
            return None
        document["id"] = document.pop("_id")
        return EmailDeliveryRecord.model_validate(document)

    def claim_email_delivery(
        self, *, org_id: str, idempotency_key: str
    ) -> EmailDeliveryRecord | None:
        document = self._email_deliveries_by_id.collection.find_one_and_update(
            {
                "organization_id": org_id,
                "idempotency_key": idempotency_key,
                "status": {"$in": ["pending", "failed"]},
            },
            {
                "$set": {
                    "status": "sending",
                    "updated_at": datetime.now(timezone.utc),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            return None
        document["id"] = document.pop("_id")
        return EmailDeliveryRecord.model_validate(document)
