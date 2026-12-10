from datetime import date


def fee_reminder(*, student_name: str, fee_title: str, amount: float, currency: str) -> tuple[str, str]:
    subject = f"Fee reminder: {fee_title}"
    body = (
        f"Hello,\n\nThis is a reminder that {student_name} has an outstanding "
        f"balance of {currency} {amount:.2f} for {fee_title}.\n\n"
        "Please contact the institute if you have already made this payment."
    )
    return subject, body


def trial_follow_up(*, student_name: str, institute_name: str, follow_up_date: date) -> tuple[str, str]:
    subject = f"Thank you for attending a trial at {institute_name}"
    body = (
        f"Hello,\n\nThank you for attending a trial class for {student_name} "
        f"at {institute_name}. We would be happy to answer any questions. "
        f"We will follow up on {follow_up_date.isoformat()}."
    )
    return subject, body


def payment_receipt(
    *, student_name: str, fee_title: str, receipt_number: str, amount: float, currency: str
) -> tuple[str, str]:
    subject = f"Payment receipt {receipt_number}"
    body = (
        f"Hello,\n\nWe received {currency} {amount:.2f} for {fee_title} "
        f"for {student_name}. Your receipt number is {receipt_number}.\n\n"
        "Thank you."
    )
    return subject, body
