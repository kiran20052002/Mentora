from datetime import date

from fastapi.testclient import TestClient


def _register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "name": "Analytics Owner",
            "email": email,
            "password": "StrongPass1",
            "organization_name": "North Academy",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_lead(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    *,
    source: str = "website",
    subject: str = "Mathematics",
) -> dict:
    contact = client.post(
        "/contacts",
        headers=headers,
        json={"parent_name": f"{name} Parent", "phone": "+91-9876500001"},
    ).json()
    response = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact["id"],
            "student_name": name,
            "grade": "Grade 8",
            "subject": subject,
            "source": source,
        },
    )
    assert response.status_code == 201
    return response.json()


def _enroll(client: TestClient, headers: dict[str, str], lead: dict) -> dict:
    assert client.patch(
        f"/leads/{lead['id']}/stage",
        headers=headers,
        json={"stage": "Qualified"},
    ).status_code == 200
    response = client.post(f"/leads/{lead['id']}/convert", headers=headers)
    assert response.status_code == 201
    return response.json()


def test_dashboard_metrics_date_windows_reports_exports_and_org_scope(
    client: TestClient,
) -> None:
    headers = _register(client, "analytics-phase7@example.com")
    other_org = _register(client, "analytics-phase7-other@example.com")
    today = date.today().isoformat()
    website_lead = _create_lead(client, headers, "Aarav Mehta")
    referral_lead = _create_lead(client, headers, "Mira Rao", source="referral")
    student = _enroll(client, headers, website_lead)
    _create_lead(client, other_org, "Foreign Student")

    batch = client.post(
        "/batches",
        headers=headers,
        json={
            "name": "Morning Math",
            "subject": "Mathematics",
            "grade": "Grade 8",
            "schedule": "Mon/Wed 9 AM",
            "capacity": 10,
            "assigned_tutor": "Tutor One",
        },
    ).json()
    assert client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": student["id"]},
    ).status_code == 200
    trial = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": referral_lead["id"],
            "scheduled_date": today,
            "scheduled_time": "10:00",
            "subject": "Mathematics",
            "batch": "Morning Math",
            "assigned_tutor": "Tutor Two",
        },
    )
    assert trial.status_code == 201

    session = client.post(
        "/attendance/sessions",
        headers=headers,
        json={"batch_id": batch["id"], "session_date": today, "topic": "Fractions"},
    ).json()
    assert client.post(
        f"/attendance/sessions/{session['id']}/records",
        headers=headers,
        json={"student_id": student["id"], "status": "Late"},
    ).status_code == 201

    test_record = client.post(
        "/tests",
        headers=headers,
        json={
            "batch_id": batch["id"],
            "title": "Fractions Quiz",
            "test_date": today,
            "max_marks": 100,
        },
    ).json()
    assert client.post(
        f"/tests/{test_record['id']}/results",
        headers=headers,
        json={"student_id": student["id"], "marks": 80},
    ).status_code == 201

    fee = client.post(
        "/fees",
        headers=headers,
        json={
            "student_id": student["id"],
            "title": "Term fees",
            "fee_type": "one_time",
            "amount": 100,
        },
    ).json()
    payment = client.post(
        f"/fees/{fee['id']}/payments",
        headers=headers,
        json={
            "amount": 25,
            "method": "UPI",
            "payment_date": today,
            "idempotency_key": "analytics-fee-payment",
        },
    )
    assert payment.status_code == 201

    dashboard = client.get(
        f"/analytics/dashboard?from_date={today}&to_date={today}",
        headers=headers,
    )
    assert dashboard.status_code == 200, dashboard.text
    metrics = dashboard.json()
    assert metrics["active_students"] == 1
    assert metrics["new_inquiries"] == 2
    assert metrics["admission_conversion_numerator"] == 1
    assert metrics["admission_conversion_denominator"] == 2
    assert metrics["admission_conversion_rate"] == 50
    assert metrics["upcoming_trial_count"] == 1
    assert metrics["outstanding_fees"] == 75
    assert metrics["collected_revenue"] == 25
    assert metrics["attendance"]["sessions"] == 1
    assert metrics["attendance"]["attendance_percentage"] == 100
    assert metrics["recent_activities"]

    lead_report = client.get(
        f"/analytics/reports/lead_sources?from_date={today}&to_date={today}&lead_source=website",
        headers=headers,
    ).json()
    assert lead_report["metrics"] == {
        "lead_count": 1,
        "enrolled_count": 1,
        "conversion_rate": 100,
    }
    website_row = next(row for row in lead_report["rows"] if row["lead_source"] == "website")
    assert website_row["lead_count"] == 1
    assert website_row["enrolled_count"] == 1
    batch_lead_report = client.get(
        f"/analytics/reports/lead_sources?from_date={today}&to_date={today}&batch_id={batch['id']}",
        headers=headers,
    ).json()
    assert batch_lead_report["metrics"]["lead_count"] == 1
    assert batch_lead_report["metrics"]["enrolled_count"] == 1

    fee_report = client.get(
        f"/analytics/reports/fees?from_date={today}&to_date={today}&batch_id={batch['id']}&subject=Mathematics&lead_source=website",
        headers=headers,
    ).json()
    assert fee_report["metrics"]["collected_revenue"] == 25
    assert fee_report["metrics"]["outstanding_fees"] == 75
    assert fee_report["rows"][0]["student_name"] == "Aarav Mehta"

    attendance_report = client.get(
        f"/analytics/reports/attendance?from_date={today}&to_date={today}&batch_id={batch['id']}&lead_source=website",
        headers=headers,
    ).json()
    assert attendance_report["metrics"]["session_count"] == 1
    assert attendance_report["metrics"]["late_count"] == 1
    assert attendance_report["metrics"]["attendance_percentage"] == 100

    academic_report = client.get(
        f"/analytics/reports/academics?from_date={today}&to_date={today}&batch_id={batch['id']}&subject=Mathematics&lead_source=website",
        headers=headers,
    ).json()
    assert academic_report["metrics"]["result_count"] == 1
    assert academic_report["metrics"]["average_percentage"] == 80

    csv_response = client.get(
        f"/analytics/reports/lead_sources/csv?from_date={today}&to_date={today}&lead_source=website",
        headers=headers,
    )
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "website,1,1,100" in csv_response.text
    assert "Foreign Student" not in csv_response.text
    assert "attachment" in csv_response.headers["content-disposition"]

    isolated = client.get(
        f"/analytics/dashboard?from_date={today}&to_date={today}",
        headers=other_org,
    ).json()
    assert isolated["active_students"] == 0
    assert isolated["new_inquiries"] == 1
    assert isolated["collected_revenue"] == 0
    assert client.get(
        f"/analytics/reports/fees?batch_id={batch['id']}", headers=other_org
    ).status_code == 403


def test_analytics_empty_results_and_date_validation(client: TestClient) -> None:
    headers = _register(client, "analytics-empty@example.com")
    today = date.today().isoformat()
    dashboard = client.get(
        f"/analytics/dashboard?from_date={today}&to_date={today}",
        headers=headers,
    ).json()
    assert dashboard["active_students"] == 0
    assert dashboard["admission_conversion_rate"] == 0
    assert dashboard["upcoming_trials"] == []
    assert dashboard["outstanding_fees"] == 0
    assert dashboard["attendance"]["attendance_percentage"] == 0
    assert dashboard["recent_activities"] == []
    report = client.get("/analytics/reports/academics", headers=headers).json()
    assert report["metrics"]["result_count"] == 0
    assert report["rows"] == []
    assert client.get(
        "/analytics/dashboard?from_date=2026-12-10&to_date=2026-12-01",
        headers=headers,
    ).status_code == 400
