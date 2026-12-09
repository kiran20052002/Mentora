from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, email: str, org_name: str) -> dict[str, str]:
    res = client.post(
        "/auth/register",
        json={
            "name": "Tutor Owner",
            "email": email,
            "password": "Password123",
            "organization_name": org_name,
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_contact_crud_archive_and_multiple_students(client: TestClient) -> None:
    headers = _auth_headers(client, "tutor1@mentora.com", "Alpha Coaching")

    create_res = client.post(
        "/contacts",
        headers=headers,
        json={
            "parent_name": "Meera Nair",
            "email": "meera@nair.com",
            "phone": "+91-9876543210",
            "student_names": ["Rohan Nair", "Diya Nair"],
            "notes": "Prefers evening batches",
        },
    )
    assert create_res.status_code == 201
    contact = create_res.json()
    contact_id = contact["id"]
    assert contact["parent_name"] == "Meera Nair"
    assert contact["student_names"] == ["Rohan Nair", "Diya Nair"]
    assert contact["is_archived"] is False

    # Associate two leads with the same contact
    for student in ("Rohan Nair", "Diya Nair"):
        lead_res = client.post(
            "/leads",
            headers=headers,
            json={
                "contact_id": contact_id,
                "student_name": student,
                "grade": "Grade 10",
                "subject": "Mathematics",
                "source": "referral",
            },
        )
        assert lead_res.status_code == 201

    detail = client.get(f"/contacts/{contact_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["lead_count"] == 2

    # Update & archive
    updated = client.patch(
        f"/contacts/{contact_id}",
        headers=headers,
        json={"phone": "+91-9999999999", "is_archived": True},
    )
    assert updated.status_code == 200
    assert updated.json()["phone"] == "+91-9999999999"
    assert updated.json()["is_archived"] is True

    active_list = client.get("/contacts?archived=false", headers=headers)
    assert active_list.json()["total"] == 0

    archived_list = client.get("/contacts?archived=true", headers=headers)
    assert archived_list.json()["total"] == 1


def test_contact_search_and_pagination(client: TestClient) -> None:
    headers = _auth_headers(client, "tutor2@mentora.com", "Beta Coaching")

    for idx in range(1, 6):
        client.post(
            "/contacts",
            headers=headers,
            json={
                "parent_name": f"Parent {idx}",
                "email": f"parent{idx}@example.com",
                "phone": f"900000000{idx}",
            },
        )

    page1 = client.get("/contacts?page=1&limit=2", headers=headers)
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 5
    assert body1["total_pages"] == 3
    assert len(body1["items"]) == 2

    page3 = client.get("/contacts?page=3&limit=2", headers=headers)
    assert len(page3.json()["items"]) == 1

    search_phone = client.get("/contacts?search=9000000003", headers=headers)
    assert search_phone.json()["total"] == 1
    assert search_phone.json()["items"][0]["parent_name"] == "Parent 3"


def test_contact_organization_isolation(client: TestClient) -> None:
    headers_a = _auth_headers(client, "orga@mentora.com", "Org A")
    headers_b = _auth_headers(client, "orgb@mentora.com", "Org B")

    contact_a = client.post(
        "/contacts",
        headers=headers_a,
        json={"parent_name": "Org A Parent", "phone": "1111111111"},
    ).json()

    assert client.get("/contacts", headers=headers_b).json()["total"] == 0
    assert client.get(f"/contacts/{contact_a['id']}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/contacts/{contact_a['id']}",
            headers=headers_b,
            json={"parent_name": "Hijack"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/contacts/{contact_a['id']}/activities",
            headers=headers_b,
            json={"type": "note", "title": "Unauthorized note"},
        ).status_code
        == 403
    )
