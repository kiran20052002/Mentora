from fastapi.testclient import TestClient


def _register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "name": "Finance Owner",
            "email": email,
            "password": "StrongPass1",
            "organization_name": "North Academy",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_student(client: TestClient, headers: dict[str, str], name: str) -> dict:
    contact = client.post(
        "/contacts",
        headers=headers,
        json={"parent_name": f"{name} Parent", "phone": "+91-9876500001"},
    ).json()
    lead = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact["id"],
            "student_name": name,
            "grade": "Grade 8",
            "subject": "Science",
            "source": "website",
        },
    ).json()
    client.patch(
        f"/leads/{lead['id']}/stage",
        headers=headers,
        json={"stage": "Qualified"},
    )
    return client.post(f"/leads/{lead['id']}/convert", headers=headers).json()


def test_installments_partial_payments_balances_receipts_and_reversal(
    client: TestClient,
) -> None:
    headers = _register(client, "fees-phase5@example.com")
    other_org = _register(client, "fees-phase5-other@example.com")
    student = _create_student(client, headers, "Aarav Mehta")
    fee_response = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Term tuition",
            "fee_type": "installments",
            "amount": 100,
            "installments": [
                {"due_date": "2026-12-10", "amount": 60},
                {"due_date": "2027-01-10", "amount": 40},
            ],
        },
    )
    assert fee_response.status_code == 201
    fee = fee_response.json()
    first, second = fee["installments"]
    assert fee["outstanding_amount"] == 100
    assert client.get(f"/fees/{fee['id']}", headers=other_org).status_code == 403
    assert client.get(f"/students/{student['id']}/fees", headers=other_org).status_code == 403

    def pay(amount: float, installment_id: str, key: str, payment_date: str = "2026-12-01") -> dict:
        response = client.post(
            f"/fees/{fee['id']}/payments",
            headers=headers,
            json={
                "amount": amount,
                "method": "UPI",
                "payment_date": payment_date,
                "installment_id": installment_id,
                "idempotency_key": key,
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    first_partial = pay(30, first["id"], "installment-one-a")
    replay = pay(30, first["id"], "installment-one-a")
    assert replay["id"] == first_partial["id"]
    assert first_partial["receipt_number"].startswith("MTR-")
    assert client.post(
        f"/fees/{fee['id']}/payments",
        headers=headers,
        json={
            "amount": 25,
            "method": "UPI",
            "payment_date": "2026-12-01",
            "installment_id": first["id"],
            "idempotency_key": "installment-one-a",
        },
    ).status_code == 409
    assert client.post(
        f"/fees/{fee['id']}/payments",
        headers=headers,
        json={
            "amount": 31,
            "method": "Cash",
            "payment_date": "2026-12-01",
            "installment_id": first["id"],
            "idempotency_key": "overpayment-attempt",
        },
    ).status_code == 400

    remaining_first = pay(30, first["id"], "installment-one-b", "2026-12-02")
    second_payment = pay(25, second["id"], "installment-two-a", "2026-12-03")
    balances = client.get(f"/fees/{fee['id']}", headers=headers).json()
    assert balances["total_paid"] == 85
    assert balances["outstanding_amount"] == 15
    assert balances["status"] == "partial"
    assert [item["paid_amount"] for item in balances["installments"]] == [60, 25]

    reversed_record = client.post(
        f"/payments/{remaining_first['id']}/reverse",
        headers=headers,
        json={"reason": "Payment entered in error"},
    )
    assert reversed_record.status_code == 201
    assert reversed_record.json()["record_type"] == "reversal"
    assert client.post(
        f"/payments/{remaining_first['id']}/reverse",
        headers=headers,
        json={"reason": "Duplicate reversal"},
    ).status_code == 409
    after_reversal = client.get(f"/fees/{fee['id']}", headers=headers).json()
    assert after_reversal["total_paid"] == 55
    assert after_reversal["outstanding_amount"] == 45
    assert after_reversal["installments"][0]["paid_amount"] == 30

    history = client.get(
        "/payments?from_date=2026-12-02&to_date=2026-12-03&method=UPI&status=confirmed",
        headers=headers,
    )
    assert history.status_code == 200
    assert {row["id"] for row in history.json()} == {second_payment["id"]}
    original_history = client.get(
        f"/payments?status=reversed&fee_id={fee['id']}", headers=headers
    ).json()
    assert {row["id"] for row in original_history} == {
        remaining_first["id"],
        reversed_record.json()["id"],
    }

    receipt = client.get(
        f"/payments/{first_partial['id']}/receipt", headers=headers
    )
    assert receipt.status_code == 200
    assert receipt.headers["content-type"].startswith("text/html")
    assert first_partial["receipt_number"] in receipt.text
    assert "Aarav Mehta" in receipt.text
    assert "attachment" in receipt.headers["content-disposition"]
    assert client.get(
        f"/payments/{first_partial['id']}/receipt", headers=other_org
    ).status_code == 403

    summary = client.get("/fees/summary", headers=headers).json()
    assert summary == {"collected_revenue": 55, "outstanding_fees": 45}
    assert client.get(
        f"/students/{student['id']}/fees", headers=headers
    ).json()[0]["id"] == fee["id"]
    assert client.get("/fees?status=partial", headers=headers).json()[0]["id"] == fee["id"]


def test_one_time_fee_validation_overpayment_and_payment_filters(client: TestClient) -> None:
    headers = _register(client, "fees-one-time@example.com")
    student = _create_student(client, headers, "Mira Rao")
    fee_response = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Registration",
            "fee_type": "one_time",
            "amount": 50,
        },
    )
    assert fee_response.status_code == 201
    fee = fee_response.json()
    assert len(fee["installments"]) == 1
    assert fee["installments"][0]["amount"] == 50
    assert client.post(
        f"/fees/{fee['id']}/payments",
        headers=headers,
        json={
            "amount": 50.01,
            "method": "Cash",
            "payment_date": "2026-12-01",
            "idempotency_key": "one-time-overpayment",
        },
    ).status_code == 400

    payment = client.post(
        f"/fees/{fee['id']}/payments",
        headers=headers,
        json={
            "amount": 50,
            "method": "Bank Transfer",
            "payment_date": "2026-12-02",
            "idempotency_key": "one-time-full-payment",
        },
    )
    assert payment.status_code == 201
    paid_fee = client.get(f"/fees/{fee['id']}", headers=headers).json()
    assert paid_fee["status"] == "paid"
    assert paid_fee["outstanding_amount"] == 0
    assert client.get("/payments?method=Cash", headers=headers).json() == []
    assert len(client.get("/payments?status=confirmed", headers=headers).json()) == 1
    assert client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Invalid schedule",
            "fee_type": "installments",
            "amount": 100,
            "installments": [{"due_date": "2026-12-10", "amount": 99}],
        },
    ).status_code == 422
