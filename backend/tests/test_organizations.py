from fastapi.testclient import TestClient


def _register_user(
    client: TestClient, email: str, org_name: str
) -> tuple[str, str]:
    res = client.post(
        "/auth/register",
        json={
            "name": "Tutor User",
            "email": email,
            "password": "Password123",
            "organization_name": org_name,
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["access_token"], data["organization"]["id"]


def test_get_and_update_current_organization_settings(client: TestClient) -> None:
    token, org_id = _register_user(client, "owner@alpha.com", "Alpha Coaching")
    headers = {"Authorization": f"Bearer {token}"}

    current = client.get("/organizations/current", headers=headers)
    assert current.status_code == 200
    assert current.json()["id"] == org_id
    assert current.json()["name"] == "Alpha Coaching"

    updated = client.patch(
        "/organizations/current/settings",
        headers=headers,
        json={
            "name": "Alpha Scholars",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "phone": "+91-9876543210",
            "address": "MG Road, Bengaluru",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["name"] == "Alpha Scholars"
    assert body["settings"]["timezone"] == "Asia/Kolkata"
    assert body["settings"]["phone"] == "+91-9876543210"
    assert body["settings"]["address"] == "MG Road, Bengaluru"


def test_cross_organization_access_is_denied(client: TestClient) -> None:
    token_a, org_a_id = _register_user(client, "owner@org-a.com", "Org A")
    token_b, org_b_id = _register_user(client, "owner@org-b.com", "Org B")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Own organization succeeds
    assert client.get(f"/organizations/{org_a_id}", headers=headers_a).status_code == 200
    assert client.get(f"/organizations/{org_b_id}", headers=headers_b).status_code == 200

    # Cross-organization read is denied
    cross_get = client.get(f"/organizations/{org_b_id}", headers=headers_a)
    assert cross_get.status_code == 403
    assert cross_get.json()["error"]["code"] == "forbidden"

    # Cross-organization settings update is denied
    cross_patch = client.patch(
        f"/organizations/{org_b_id}/settings",
        headers=headers_a,
        json={"name": "Hijacked Org"},
    )
    assert cross_patch.status_code == 403
    assert cross_patch.json()["error"]["code"] == "forbidden"
