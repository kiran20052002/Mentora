from fastapi.testclient import TestClient


def _register(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/register",
        json={
            "name": "Tutor Owner",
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
            "grade": "Grade 10",
            "subject": "Mathematics",
            "source": "website",
        },
    ).json()
    client.patch(
        f"/leads/{lead['id']}/stage",
        headers=headers,
        json={"stage": "Qualified"},
    )
    response = client.post(f"/leads/{lead['id']}/convert", headers=headers)
    assert response.status_code == 201
    return response.json()


def _create_batch(client: TestClient, headers: dict[str, str], capacity: int = 2) -> dict:
    response = client.post(
        "/batches",
        headers=headers,
        json={
            "name": "Evening Algebra",
            "subject": "Mathematics",
            "grade": "Grade 10",
            "schedule": "Mon/Wed 5:00 PM",
            "capacity": capacity,
            "assigned_tutor": "Ms. Rao",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_batch_crud_capacity_assignments_and_organization_scope(client: TestClient) -> None:
    headers = _register(client, "batch-phase4@example.com")
    other_org = _register(client, "other-batch@example.com")
    batch = _create_batch(client, headers, capacity=1)
    student = _create_student(client, headers, "Aarav Mehta")

    assigned = client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": student["id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["enrolled_student_count"] == 1
    assert assigned.json()["student_ids"] == [student["id"]]
    assert client.get(f"/batches/{batch['id']}/students", headers=headers).json()[0]["id"] == student["id"]

    duplicate = client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": student["id"]},
    )
    assert duplicate.status_code == 409

    second_student = _create_student(client, headers, "Mira Rao")
    full = client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": second_student["id"]},
    )
    assert full.status_code == 409

    expand = client.patch(
        f"/batches/{batch['id']}", headers=headers, json={"capacity": 2}
    )
    assert expand.status_code == 200
    assigned_second = client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": second_student["id"]},
    )
    assert assigned_second.status_code == 200
    cannot_shrink = client.patch(
        f"/batches/{batch['id']}", headers=headers, json={"capacity": 1}
    )
    assert cannot_shrink.status_code == 400

    updated = client.patch(
        f"/batches/{batch['id']}",
        headers=headers,
        json={"schedule": "Tue/Thu 6:00 PM", "capacity": 3},
    )
    assert updated.status_code == 200
    assert updated.json()["schedule"] == "Tue/Thu 6:00 PM"
    assert client.get(f"/batches/{batch['id']}", headers=other_org).status_code == 403
    assert client.get("/batches", headers=other_org).json() == []
    foreign_student = _create_student(client, other_org, "Foreign Student")
    assert client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": foreign_student["id"]},
    ).status_code == 403

    removed = client.delete(
        f"/batches/{batch['id']}/students/{student['id']}", headers=headers
    )
    assert removed.status_code == 200
    assert removed.json()["enrolled_student_count"] == 1
    removed_second = client.delete(
        f"/batches/{batch['id']}/students/{second_student['id']}", headers=headers
    )
    assert removed_second.json()["enrolled_student_count"] == 0
    assert client.delete(f"/batches/{batch['id']}", headers=headers).status_code == 204
    assert client.get(f"/batches/{batch['id']}", headers=headers).status_code == 404


def test_attendance_duplicate_prevention_history_filters_and_percentage(client: TestClient) -> None:
    headers = _register(client, "attendance-phase4@example.com")
    other_org = _register(client, "attendance-other@example.com")
    batch = _create_batch(client, headers, capacity=3)
    students = [
        _create_student(client, headers, "Student Present"),
        _create_student(client, headers, "Student Late"),
        _create_student(client, headers, "Student Absent"),
    ]
    for student in students:
        assert client.post(
            f"/batches/{batch['id']}/students",
            headers=headers,
            json={"student_id": student["id"]},
        ).status_code == 200

    session = client.post(
        "/attendance/sessions",
        headers=headers,
        json={"batch_id": batch["id"], "session_date": "2026-12-01", "topic": "Linear equations"},
    )
    assert session.status_code == 201
    session_id = session.json()["id"]
    assert client.get(
        f"/attendance/sessions/{session_id}", headers=other_org
    ).status_code == 403
    for student, attendance_status in zip(students, ["Present", "Late", "Absent"]):
        response = client.post(
            f"/attendance/sessions/{session_id}/records",
            headers=headers,
            json={"student_id": student["id"], "status": attendance_status},
        )
        assert response.status_code == 201
    duplicate = client.post(
        f"/attendance/sessions/{session_id}/records",
        headers=headers,
        json={"student_id": students[0]["id"], "status": "Absent"},
    )
    assert duplicate.status_code == 409

    summary = client.get(
        f"/attendance/summary?batch_id={batch['id']}", headers=headers
    ).json()
    assert summary == {
        "total_sessions": 1,
        "marked_entries": 3,
        "present_count": 1,
        "absent_count": 1,
        "late_count": 1,
        "attendance_percentage": 66.67,
    }
    history = client.get(
        f"/attendance/history?batch_id={batch['id']}&status=Late&from_date=2026-12-01",
        headers=headers,
    ).json()
    assert len(history) == 1
    assert history[0]["student_id"] == students[1]["id"]

    changed = client.patch(
        f"/attendance/sessions/{session_id}/records/{students[2]['id']}",
        headers=headers,
        json={"status": "Present"},
    )
    assert changed.status_code == 200
    assert changed.json()["status"] == "Present"
    assert len(client.get(
        f"/attendance/sessions/{session_id}/records", headers=headers
    ).json()) == 3


def test_test_marks_validation_percentages_and_performance_history(client: TestClient) -> None:
    headers = _register(client, "academics-phase4@example.com")
    other_org = _register(client, "academics-other@example.com")
    batch = _create_batch(client, headers, capacity=2)
    student = _create_student(client, headers, "Nisha Patel")
    client.post(
        f"/batches/{batch['id']}/students",
        headers=headers,
        json={"student_id": student["id"]},
    )

    first = client.post(
        "/tests",
        headers=headers,
        json={
            "batch_id": batch["id"],
            "title": "Algebra Quiz",
            "test_date": "2026-11-01",
            "max_marks": 20,
        },
    )
    assert first.status_code == 201
    assert client.get(f"/tests/{first.json()['id']}", headers=other_org).status_code == 403
    assert client.get(
        f"/students/{student['id']}/performance", headers=other_org
    ).status_code == 403
    result = client.post(
        f"/tests/{first.json()['id']}/results",
        headers=headers,
        json={"student_id": student["id"], "marks": 15},
    )
    assert result.status_code == 201
    assert result.json()["percentage"] == 75
    assert client.post(
        f"/tests/{first.json()['id']}/results",
        headers=headers,
        json={"student_id": student["id"], "marks": 10},
    ).status_code == 409
    assert client.post(
        f"/tests/{first.json()['id']}/results",
        headers=headers,
        json={"student_id": student["id"], "marks": 21},
    ).status_code == 400

    second = client.post(
        "/tests",
        headers=headers,
        json={
            "batch_id": batch["id"],
            "title": "Geometry Quiz",
            "test_date": "2026-12-01",
            "max_marks": 40,
        },
    ).json()
    updated_result = client.post(
        f"/tests/{second['id']}/results",
        headers=headers,
        json={"student_id": student["id"], "marks": 30},
    )
    assert updated_result.json()["percentage"] == 75
    performance = client.get(
        f"/students/{student['id']}/performance", headers=headers
    ).json()
    assert performance["average_percentage"] == 75
    assert [point["test_title"] for point in performance["trend"]] == [
        "Algebra Quiz",
        "Geometry Quiz",
    ]

    changed_maximum = client.patch(
        f"/tests/{first.json()['id']}",
        headers=headers,
        json={"max_marks": 30},
    )
    assert changed_maximum.status_code == 200
    refreshed_results = client.get(
        f"/tests/{first.json()['id']}/results", headers=headers
    ).json()
    assert refreshed_results[0]["percentage"] == 50
    below_recorded_marks = client.patch(
        f"/tests/{first.json()['id']}",
        headers=headers,
        json={"max_marks": 14},
    )
    assert below_recorded_marks.status_code == 400

    assert client.patch(
        f"/tests/{first.json()['id']}/results/{student['id']}",
        headers=headers,
        json={"marks": 10},
    ).json()["percentage"] == 33.33
    assert client.get(
        f"/students/{student['id']}/performance", headers=headers
    ).json()["average_percentage"] == 54.17