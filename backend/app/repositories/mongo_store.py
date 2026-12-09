import json
import threading
from collections.abc import Iterator, MutableMapping, MutableSet
from datetime import date, datetime, time, timezone
from typing import Any, Generic, TypeVar

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from app.core.exceptions import ConflictError
from app.repositories.store import InMemoryStore
from app.schemas.academic import TestRecord, TestResultRecord
from app.schemas.activity import ActivityRecord
from app.schemas.attendance import AttendanceEntryRecord, AttendanceSessionRecord
from app.schemas.auth import UserRecord
from app.schemas.batch import BatchRecord
from app.schemas.contact import ContactRecord
from app.schemas.fee import FeeRecord, PaymentRecord
from app.schemas.lead import LeadRecord
from app.schemas.organization import OrganizationRecord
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
        ):
            database[collection_name].create_index("organization_id")
        database["attendance_entries"].create_index(
            [("session_id", 1), ("student_id", 1)], unique=True
        )
        database["test_results"].create_index(
            [("test_id", 1), ("student_id", 1)], unique=True
        )
        database["payments"].create_index("receipt_number", unique=True)
        database["payments"].create_index(
            [("organization_id", 1), ("idempotency_key", 1)],
            unique=True,
            partialFilterExpression={"idempotency_key": {"$type": "string"}},
        )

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
                raise ConflictError("This payment request has already been recorded.") from exc
            raise ConflictError("A payment receipt with this number already exists.") from exc
