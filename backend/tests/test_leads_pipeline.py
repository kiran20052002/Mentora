from fastapi.testclient import TestClient


def _setup_org_and_contact(
    client: TestClient, email: str, org_name: str
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/auth/register",
        json={
            "name": "Lead Owner",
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
            "parent_name": "Suresh Kulkarni",
            "email": "suresh@kulkarni.com",
            "phone": "+91-9811112222",
        },
    ).json()
    return headers, contact["id"]


def test_lead_crud_search_filters_and_pagination(client: TestClient) -> None:
    headers, contact_id = _setup_org_and_contact(
        client, "leads@mentora.com", "Apex Academy"
    )

    lead1 = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact_id,
            "student_name": "Ananya Kulkarni",
            "grade": "Grade 11",
            "subject": "Physics",
            "source": "website",
            "preferred_batch": "Evening 5PM",
        },
    )
    assert lead1.status_code == 201
    lead1_id = lead1.json()["id"]
    assert lead1.json()["stage"] == "Inquiry"
    assert lead1.json()["contact_name"] == "Suresh Kulkarni"

    lead2 = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact_id,
            "student_name": "Kabir Kulkarni",
            "grade": "Grade 9",
            "subject": "Chemistry",
            "source": "referral",
        },
    )
    assert lead2.status_code == 201

    # Filter by source & search by subject
    filtered = client.get("/leads?source=referral&search=Chemistry", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["student_name"] == "Kabir Kulkarni"

    # Update lead
    updated = client.patch(
        f"/leads/{lead1_id}",
        headers=headers,
        json={"preferred_batch": "Morning 7AM"},
    )
    assert updated.status_code == 200
    assert updated.json()["preferred_batch"] == "Morning 7AM"

    # Pagination
    paged = client.get("/leads?page=1&limit=1", headers=headers)
    assert paged.json()["total"] == 2
    assert paged.json()["total_pages"] == 2
    assert len(paged.json()["items"]) == 1

    # Delete lead
    del_res = client.delete(f"/leads/{lead2.json()['id']}", headers=headers)
    assert del_res.status_code == 204
    assert client.get("/leads", headers=headers).json()["total"] == 1


def test_pipeline_stage_transitions_lost_reason_and_activities(
    client: TestClient,
) -> None:
    headers, contact_id = _setup_org_and_contact(
        client, "pipeline@mentora.com", "Pipeline Academy"
    )
    lead = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact_id,
            "student_name": "Ishaan Verma",
            "grade": "Grade 12",
            "subject": "Mathematics",
            "source": "walk_in",
        },
    ).json()
    lead_id = lead["id"]

    # Invalid direct jump: Inquiry -> Enrolled should fail
    invalid_jump = client.patch(
        f"/leads/{lead_id}/stage",
        headers=headers,
        json={"stage": "Enrolled"},
    )
    assert invalid_jump.status_code == 400
    assert invalid_jump.json()["error"]["code"] == "bad_request"

    # Valid transitions: Inquiry -> Qualified -> Trial -> Enrolled
    for next_stage in ("Qualified", "Trial", "Enrolled"):
        res = client.patch(
            f"/leads/{lead_id}/stage",
            headers=headers,
            json={"stage": next_stage},
        )
        assert res.status_code == 200
        assert res.json()["stage"] == next_stage

    # Enrolled is terminal
    after_enrolled = client.patch(
        f"/leads/{lead_id}/stage",
        headers=headers,
        json={"stage": "Lost", "lost_reason": "Changed mind"},
    )
    assert after_enrolled.status_code == 400

    # Log manual call & note activities on lead
    act_res = client.post(
        f"/leads/{lead_id}/activities",
        headers=headers,
        json={
            "type": "call",
            "title": "Welcome call with parent",
            "description": "Confirmed batch timings.",
        },
    )
    assert act_res.status_code == 201

    timeline = client.get(f"/leads/{lead_id}/activities", headers=headers)
    assert timeline.status_code == 200
    types = [item["type"] for item in timeline.json()]
    assert "call" in types
    assert types.count("stage_change") == 4  # initial + 3 transitions

    # Contact timeline also reflects linked lead activities
    contact_timeline = client.get(
        f"/contacts/{contact_id}/activities", headers=headers
    )
    assert contact_timeline.status_code == 200
    assert len(contact_timeline.json()) >= 5

    # Lost reason enforcement on another lead
    lead2 = client.post(
        "/leads",
        headers=headers,
        json={
            "contact_id": contact_id,
            "student_name": "Riya Verma",
            "grade": "Grade 8",
            "subject": "Science",
            "source": "phone",
        },
    ).json()

    lost_without_reason = client.patch(
        f"/leads/{lead2['id']}/stage",
        headers=headers,
        json={"stage": "Lost"},
    )
    assert lost_without_reason.status_code == 400

    lost_with_reason = client.patch(
        f"/leads/{lead2['id']}/stage",
        headers=headers,
        json={"stage": "Lost", "lost_reason": "Schedule conflict"},
    )
    assert lost_with_reason.status_code == 200
    assert lost_with_reason.json()["lost_reason"] == "Schedule conflict"


def test_lead_organization_isolation(client: TestClient) -> None:
    headers_a, contact_a_id = _setup_org_and_contact(
        client, "lead-a@mentora.com", "Org A"
    )
    headers_b, _ = _setup_org_and_contact(client, "lead-b@mentora.com", "Org B")

    lead_a = client.post(
        "/leads",
        headers=headers_a,
        json={
            "contact_id": contact_a_id,
            "student_name": "Secret Student",
            "grade": "Grade 10",
            "subject": "Math",
            "source": "website",
        },
    ).json()

    # Org B cannot see, modify, transition, delete, or add activities to Org A's lead
    assert client.get("/leads", headers=headers_b).json()["total"] == 0
    assert client.get(f"/leads/{lead_a['id']}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/leads/{lead_a['id']}/stage",
            headers=headers_b,
            json={"stage": "Qualified"},
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/leads/{lead_a['id']}", headers=headers_b).status_code == 403
    )
    # Org B cannot create a lead referencing Org A's contact
    assert (
        client.post(
            "/leads",
            headers=headers_b,
            json={
                "contact_id": contact_a_id,
                "student_name": "Cross Org",
                "grade": "Grade 9",
                "subject": "English",
                "source": "other",
            },
        ).status_code
        == 403
    )
