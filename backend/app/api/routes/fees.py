from datetime import date, datetime, timezone
from html import escape
from functools import partial
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_organization, get_current_user
from app.core.exceptions import BadRequestError, ServiceUnavailableError
from app.repositories.store import store
from app.schemas.notifications import EmailDeliveryRecord
from app.schemas.auth import UserRecord
from app.schemas.fee import (
    FeeCreateRequest,
    FeePublic,
    FeeStatus,
    FeeSummary,
    PaymentCreateRequest,
    PaymentMethod,
    PaymentPublic,
    PaymentReversalRequest,
    PaymentStatus,
)
from app.schemas.organization import OrganizationRecord
from app.services.email_service import EmailDeliveryError, EmailService
from app.services.email_templates import payment_receipt as render_payment_receipt_email
from app.services.notifications import create_user_notification

router = APIRouter(tags=["fees"])
fees_router = APIRouter(prefix="/fees", tags=["fees"])
payments_router = APIRouter(prefix="/payments", tags=["payments"])


@fees_router.get("", response_model=list[FeePublic])
async def list_fees(
    student_id: str | None = Query(default=None),
    status_filter: FeeStatus | None = Query(default=None, alias="status"),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[FeePublic]:
    return store.list_fees(
        org_id=current_org.id,
        student_id=student_id,
        status_filter=status_filter,
    )


@fees_router.post("", response_model=FeePublic, status_code=status.HTTP_201_CREATED)
async def create_fee(
    payload: FeeCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> FeePublic:
    return store.create_fee(org_id=current_org.id, user=current_user, payload=payload)


@fees_router.get("/summary", response_model=FeeSummary)
async def fee_summary(
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> FeeSummary:
    return store.get_fee_summary(org_id=current_org.id)


@fees_router.get("/{fee_id}", response_model=FeePublic)
async def get_fee(
    fee_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> FeePublic:
    return store.get_fee_public_for_org(fee_id=fee_id, org_id=current_org.id)


@fees_router.post(
    "/{fee_id}/payments",
    response_model=PaymentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_payment(
    fee_id: str,
    payload: PaymentCreateRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> PaymentPublic:
    return store.create_payment(
        fee_id=fee_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@router.get("/students/{student_id}/fees", response_model=list[FeePublic])
async def student_fees(
    student_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[FeePublic]:
    return store.list_fees(org_id=current_org.id, student_id=student_id)


@payments_router.get("", response_model=list[PaymentPublic])
async def list_payments(
    student_id: str | None = Query(default=None),
    fee_id: str | None = Query(default=None),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    method: PaymentMethod | None = Query(default=None),
    status_filter: PaymentStatus | None = Query(default=None, alias="status"),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> list[PaymentPublic]:
    if from_date and to_date and from_date > to_date:
        raise BadRequestError("from_date cannot be after to_date.")
    return store.list_payments(
        org_id=current_org.id,
        student_id=student_id,
        fee_id=fee_id,
        from_date=from_date,
        to_date=to_date,
        method=method,
        status_filter=status_filter,
    )


@payments_router.post(
    "/{payment_id}/reverse",
    response_model=PaymentPublic,
    status_code=status.HTTP_201_CREATED,
)
async def reverse_payment(
    payment_id: str,
    payload: PaymentReversalRequest,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> PaymentPublic:
    return store.reverse_payment(
        payment_id=payment_id,
        org_id=current_org.id,
        user=current_user,
        payload=payload,
    )


@payments_router.get("/{payment_id}/receipt")
async def payment_receipt(
    payment_id: str,
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> Response:
    payment, fee = store.get_payment_receipt(payment_id=payment_id, org_id=current_org.id)
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Receipt {escape(payment.receipt_number)}</title>
<style>body{{font:16px Arial,sans-serif;max-width:680px;margin:40px auto;padding:24px;color:#0f172a}}
h1{{color:#4338ca}}.row{{display:flex;justify-content:space-between;border-bottom:1px solid #e2e8f0;padding:12px 0}}
.amount{{font-size:24px;font-weight:bold}}@media print{{button{{display:none}}body{{margin:0}}}}</style>
</head><body><h1>{escape(current_org.name)}</h1><h2>Payment receipt</h2>
<div class="row"><span>Receipt number</span><strong>{escape(payment.receipt_number)}</strong></div>
<div class="row"><span>Student</span><strong>{escape(payment.student_name)}</strong></div>
<div class="row"><span>Fee</span><strong>{escape(payment.fee_title)}</strong></div>
<div class="row"><span>Payment date</span><strong>{payment.payment_date.isoformat()}</strong></div>
<div class="row"><span>Method</span><strong>{escape(payment.method)}</strong></div>
<div class="row"><span>Amount received</span><strong class="amount">{escape(current_org.settings.currency)} {payment.amount:.2f}</strong></div>
<div class="row"><span>Fee balance remaining</span><strong>{escape(current_org.settings.currency)} {fee.outstanding_amount:.2f}</strong></div>
<div class="row"><span>Record status</span><strong>{escape(payment.status)}</strong></div>
<button onclick="window.print()">Print receipt</button></body></html>"""
    return Response(
        content=html,
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="receipt-{payment.receipt_number}.html"'
        },
    )


@payments_router.post(
    "/{payment_id}/receipt/email",
    response_model=EmailDeliveryRecord,
)
async def email_payment_receipt(
    payment_id: str,
    current_user: UserRecord = Depends(get_current_user),
    current_org: OrganizationRecord = Depends(get_current_organization),
) -> EmailDeliveryRecord:
    payment, _ = store.get_payment_receipt(
        payment_id=payment_id, org_id=current_org.id
    )
    student = store.get_student_public_for_org(
        student_id=payment.student_id, org_id=current_org.id
    )
    contact = store.get_contact_for_org(
        contact_id=student.contact_id, org_id=current_org.id
    )
    if not contact.email:
        raise BadRequestError("The student's contact must have an email address.")

    idempotency_key = f"receipt:{payment.id}"
    existing = store.get_email_delivery(
        org_id=current_org.id,
        idempotency_key=idempotency_key,
    )
    if existing and existing.status == "sent":
        return existing

    now = datetime.now(timezone.utc)
    delivery = store.save_email_delivery(
        EmailDeliveryRecord(
            id=str(uuid.uuid4()),
            organization_id=current_org.id,
            user_id=current_user.id,
            recipient=contact.email,
            template="payment_receipt",
            idempotency_key=idempotency_key,
            provider="smtp",
            status="pending",
            created_at=now,
            updated_at=now,
        )
    )
    delivery = store.claim_email_delivery(
        org_id=current_org.id,
        idempotency_key=idempotency_key,
    )
    if delivery is None:
        existing = store.get_email_delivery(
            org_id=current_org.id,
            idempotency_key=idempotency_key,
        )
        if existing is None:
            raise ServiceUnavailableError("Receipt email delivery could not be claimed.")
        return existing
    subject, body = render_payment_receipt_email(
        student_name=payment.student_name,
        fee_title=payment.fee_title,
        receipt_number=payment.receipt_number,
        amount=payment.amount,
        currency=current_org.settings.currency,
    )
    try:
        result = await run_in_threadpool(
            partial(
                EmailService().send,
                recipient=contact.email,
                subject=subject,
                body=body,
                idempotency_key=idempotency_key,
            )
        )
    except EmailDeliveryError as exc:
        failed = delivery.model_copy(
            update={
                "status": "failed",
                "error_code": exc.code,
                "updated_at": datetime.now(timezone.utc),
            }
        )
        store.update_email_delivery(failed)
        raise ServiceUnavailableError("Receipt email could not be delivered.") from exc

    sent = delivery.model_copy(
        update={
            "provider": result.provider,
            "provider_message_id": result.message_id,
            "status": "sent",
            "error_code": None,
            "updated_at": datetime.now(timezone.utc),
        }
    )
    store.update_email_delivery(sent)
    create_user_notification(
        org_id=current_org.id,
        user_id=current_user.id,
        notification_type="payment_receipt",
        title="Payment receipt emailed",
        message=f"Receipt {payment.receipt_number} was emailed to the contact.",
        link="/fees",
        dedupe_key=f"receipt:{payment.id}:sent",
    )
    return sent


router.include_router(fees_router)
router.include_router(payments_router)
