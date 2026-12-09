from fastapi.testclient import TestClient


def _setup_lead(
    client: TestClient, email: str, org_name: str, student_name: str = "Aarav Mehta"
) -> tuple[dict[str, str], str, str]:
    reg = client.post(
        "/auth/register",
        json={
            "name": "Institute Owner",
            "email": email,
            "password": "Password123",
            "organization_name": org_name,
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    contact = client.post(
        "/contacts",
        headers=headers,
        json={
            "parent_name": "Rajesh Mehta",
            "email": "rajesh@example.com",
            "phone": "+91-9876500001",
        },
    ).json()

    lead = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact["id"],
            "student_name": student_name,
            "grade": "Grade 10",
            "subject": "Mathematics",
            "source": "website",
            "preferred_batch": "Evening 5PM",
        },
    ).json()

    return headers, contact["id"], lead["id"]


def test_schedule_trial_conflict_detection_and_cancellation(
    client: TestClient,
) -> None:
    headers, _, lead1_id = _setup_lead(
        client, "trials@mentora.com", "Apex Coaching", "Student One"
    )
    # Create a second lead in same org
    contact_id = client.get("/contacts", headers=headers).json()["items"][0]["id"]
    lead2_id = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact_id,
            "student_name": "Student Two",
            "grade": "Grade 10",
            "subject": "Mathematics",
            "source": "referral",
        },
    ).json()["id"]

    t1 = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": lead1_id,
            "scheduled_date": "2026-12-20",
            "scheduled_time": "17:00",
            "subject": "Mathematics",
            "batch": "Evening 5PM",
            "assigned_tutor": "Ms. Kapoor",
        },
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]
    assert t1.json()["status"] == "Scheduled"

    # Tutor conflict at same date/time
    tutor_conflict = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": lead2_id,
            "scheduled_date": "2026-12-20",
            "scheduled_time": "17:00",
            "subject": "Mathematics",
            "batch": "Evening 5PM",
            "assigned_tutor": "ms. kapoor",
        },
    )
    assert tutor_conflict.status_code == 409
    assert tutor_conflict.json()["error"]["code"] == "conflict"

    # Lead conflict at same date/time with different tutor
    lead_conflict = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": lead1_id,
            "scheduled_date": "2026-12-20",
            "scheduled_time": "17:00",
            "subject": "Physics",
            "batch": "Evening 5PM",
            "assigned_tutor": "Mr. Verma",
        },
    )
    assert lead_conflict.status_code == 409

    # Cancelling t1 frees the slot
    cancel_res = client.patch(
        f"/trials/{t1_id}",
        headers=headers,
        json={"status": "Cancelled"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "Cancelled"

    t2 = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": lead2_id,
            "scheduled_date": "2026-12-20",
            "scheduled_time": "17:00",
            "subject": "Mathematics",
            "batch": "Evening 5PM",
            "assigned_tutor": "Ms. Kapoor",
        },
    )
    assert t2.status_code == 201


def test_trial_outcomes_and_timeline_entries(client: TestClient) -> None:
    headers, _, lead_id = _setup_lead(
        client, "outcomes@mentora.com", "Outcome Academy"
    )
    trial = client.post(
        "/trials",
        headers=headers,
        json={
            "lead_id": lead_id,
            "scheduled_date": "2026-12-21",
            "scheduled_time": "16:30",
            "subject": "Physics",
            "batch": "Afternoon 4:30PM",
            "assigned_tutor": "Dr. Rao",
        },
    ).json()

    outcome_res = client.post(
        f"/trials/{trial['id']}/outcome",
        headers=headers,
        json={
            "status": "Completed",
            "attendance": True,
            "tutor_feedback": "Strong grasp of mechanics.",
            "parent_feedback": "Liked the teaching pace.",
            "outcome": "interested",
            "follow_up_date": "2026-12-23",
        },
    )
    assert outcome_res.status_code == 200
    body = outcome_res.json()
    assert body["status"] == "Completed"
    assert body["attendance"] is True
    assert body["outcome"] == "interested"
    assert body["follow_up_date"] == "2026-12-23"

    timeline = client.get(f"/leads/{lead_id}/activities", headers=headers).json()
    trial_events = [a for a in timeline if a["type"] == "trial_event"]
    assert len(trial_events) == 2
    assert any("Trial outcome recorded: interested" in a["title"] for a in trial_events)


def test_lead_to_student_conversion_and_duplicate_prevention(
    client: TestClient,
) -> None:
    headers, contact_id, lead_id = _setup_lead(
        client, "convert@mentora.com", "Enroll Academy"
    )

    # Cannot convert Inquiry lead directly
    early = client.post(f"/leads/{lead_id}/convert", headers=headers)
    assert early.status_code == 400
    assert early.json()["error"]["code"] == "bad_request"

    # Qualify and move to Trial
    client.patch(f"/leads/{lead_id}/stage", headers=headers, json={"stage": "Qualified"})
    client.patch(f"/leads/{lead_id}/stage", headers=headers, json={"stage": "Trial"})

    convert_res = client.post(
        f"/leads/{lead_id}/convert",
        headers=headers,
        json={"batch": "Evening 5PM"},
    )
    assert convert_res.status_code == 201
    student = convert_res.json()
    assert student["lifecycle_status"] == "Active"
    assert student["lead_id"] == lead_id
    assert student["contact_id"] == contact_id
    assert student["student_name"] == "Aarav Mehta"
    assert student["batch"] == "Evening 5PM"

    # Lead stage updated to Enrolled and history preserved
    lead_after = client.get(f"/leads/{lead_id}", headers=headers).json()
    assert lead_after["stage"] == "Enrolled"
    activities = client.get(f"/leads/{lead_id}/activities", headers=headers).json()
    assert len(activities) >= 4

    # Duplicate conversion prevented
    dup_res = client.post(f"/leads/{lead_id}/convert", headers=headers)
    assert dup_res.status_code == 409
    assert dup_res.json()["error"]["code"] == "conflict"

    # Student appears in /students
    students = client.get("/students", headers=headers).json()
    assert len(students) == 1
    assert students[0]["id"] == student["id"]


def test_trial_and_student_organization_isolation(client: TestClient) -> None:
    headers_a, _, lead_a_id = _setup_lead(
        client, "orga-t@mentora.com", "Org A"
    )
    headers_b, _, _ = _setup_lead(client, "orgb-t@mentora.com", "Org B")

    trial_a = client.post(
        "/trials",
        headers=headers_a,
        json={
            "lead_id": lead_a_id,
            "scheduled_date": "2026-12-22",
            "scheduled_time": "18:00",
            "subject": "Math",
            "batch": "Batch A",
            "assigned_tutor": "Tutor A",
        },
    ).json()

    client.patch(f"/leads/{lead_a_id}/stage", headers=headers_a, json={"stage": "Qualified"})
    student_a = client.post(f"/leads/{lead_a_id}/convert", headers=headers_a).json()

    assert client.get("/trials", headers=headers_b).json() == []
    assert client.get(f"/trials/{trial_a['id']}", headers=headers_b).status_code == 403
    assert (
        client.post(
            f"/trials/{trial_a['id']}/outcome",
            headers=headers_b,
            json={
                "status": "Completed",
                "attendance": True,
                "outcome": "interested",
            },
        ).status_code
        == 403
    )

    assert client.get("/students", headers=headers_b).json() == []
    assert client.get(f"/students/{student_a['id']}", headers=headers_b).status_code == 403
    assert client.post(f"/leads/{lead_a_id}/convert", headers=headers_b).status_code == 403
