from datetime import date
from html import escape

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_organization, get_current_user
from app.core.exceptions import BadRequestError
from app.repositories.store import store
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


router.include_router(fees_router)
router.include_router(payments_router)
