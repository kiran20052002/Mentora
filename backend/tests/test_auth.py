from datetime import timedelta
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import create_access_token
from app.repositories.store import store


def _register_payload(
    *,
    name: str = "Aarav Sharma",
    email: str = "aarav@mentora.com",
    password: str = "StrongPass1",
    organization_name: str = "Sharma Academy",
) -> dict[str, str]:
    return {
        "name": name,
        "email": email,
        "password": password,
        "organization_name": organization_name,
    }


def test_register_creates_user_and_organization_as_owner(client: TestClient) -> None:
    res = client.post("/auth/register", json=_register_payload())
    assert res.status_code == 201
    data = res.json()

    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["name"] == "Aarav Sharma"
    assert data["user"]["email"] == "aarav@mentora.com"
    assert data["user"]["role"] == "owner"
    assert "hashed_password" not in data["user"]
    assert "password" not in data["user"]

    assert data["organization"]["name"] == "Sharma Academy"
    assert data["organization"]["owner_id"] == data["user"]["id"]
    assert data["user"]["organization_id"] == data["organization"]["id"]

    stored = store.get_user_by_email("aarav@mentora.com")
    assert stored is not None
    assert stored.hashed_password != "StrongPass1"
    assert stored.hashed_password.startswith("$2")


def test_register_validation_errors(client: TestClient) -> None:
    res = client.post(
        "/auth/register",
        json=_register_payload(name="A", email="not-an-email", password="short"),
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "validation_error"


def test_register_prevents_duplicate_email(client: TestClient) -> None:
    first = client.post("/auth/register", json=_register_payload())
    assert first.status_code == 201

    duplicate = client.post(
        "/auth/register",
        json=_register_payload(email="AARAV@mentora.com"),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "conflict"


def test_login_success_and_me_endpoint(client: TestClient) -> None:
    client.post("/auth/register", json=_register_payload())

    login_res = client.post(
        "/auth/login",
        json={"email": "aarav@mentora.com", "password": "StrongPass1"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]

    me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "aarav@mentora.com"
    assert me_res.json()["organization"]["name"] == "Sharma Academy"


def test_login_invalid_credentials(client: TestClient) -> None:
    client.post("/auth/register", json=_register_payload())

    wrong_pw = client.post(
        "/auth/login",
        json={"email": "aarav@mentora.com", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["error"]["code"] == "authentication_error"

    unknown_email = client.post(
        "/auth/login",
        json={"email": "nobody@mentora.com", "password": "StrongPass1"},
    )
    assert unknown_email.status_code == 401
    assert unknown_email.json()["error"]["code"] == "authentication_error"


def test_missing_invalid_and_expired_tokens(client: TestClient) -> None:
    reg = client.post("/auth/register", json=_register_payload()).json()

    missing = client.get("/auth/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "authentication_error"

    malformed = client.get(
        "/auth/me", headers={"Authorization": "Bearer not-a-real-jwt"}
    )
    assert malformed.status_code == 401
    assert malformed.json()["error"]["code"] == "authentication_error"

    expired_token = create_access_token(
        subject=reg["user"]["id"],
        organization_id=reg["organization"]["id"],
        role="owner",
        expires_delta=timedelta(seconds=-5),
    )
    expired = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert expired.status_code == 401
    assert "expired" in expired.json()["error"]["message"].lower()


def test_logout_revokes_token(client: TestClient) -> None:
    reg = client.post("/auth/register", json=_register_payload()).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    logout_res = client.post("/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_after_logout = client.get("/auth/me", headers=headers)
    assert me_after_logout.status_code == 401
    assert "revoked" in me_after_logout.json()["error"]["message"].lower()


def test_auth_rate_limiting(client: TestClient) -> None:
    settings = get_settings()
    for _ in range(settings.auth_rate_limit_requests):
        res = client.post(
            "/auth/login",
            json={"email": "nobody@mentora.com", "password": "Password1"},
        )
        assert res.status_code == 401

    limited = client.post(
        "/auth/login",
        json={"email": "nobody@mentora.com", "password": "Password1"},
    )
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limit_exceeded"
