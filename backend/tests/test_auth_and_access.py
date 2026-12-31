"""
Phase 1 backend tests covering:
- Owner signup creates a PG and unique join code
- Resident signup with valid, invalid, and expired PG codes
- Approval workflow (pending -> active -> removed, and pending -> rejected)
- Strict role-based access control and cross-PG tenant isolation
- Login rate limiting (HTTP 429 after too many failures)
- Password hashing (never stored in plaintext or exposed in responses)
"""

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models import PG, User


def _signup_owner(
    client: TestClient,
    email: str = "owner1@example.com",
    pg_name: str = "Sri Sai PG",
):
    resp = client.post(
        "/api/auth/owner/signup",
        json={
            "name": "Ramesh Kumar",
            "email": email,
            "phone": "9876543210",
            "password": "StrongPassword123",
            "pg_name": pg_name,
            "pg_address": "12th Main, BTM Layout, Bengaluru",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _get_pg_code(client: TestClient, owner_token: str) -> str:
    resp = client.get(
        "/api/owner/pg", headers={"Authorization": f"Bearer {owner_token}"}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["join_code"]


def _signup_resident(
    client: TestClient,
    pg_code: str,
    email: str = "ananya@example.com",
    name: str = "Ananya Rao",
    room_number: str = "204",
):
    return client.post(
        "/api/auth/resident/signup",
        json={
            "name": name,
            "room_number": room_number,
            "phone": "9123456780",
            "email": email,
            "password": "ResidentPassword123",
            "pg_code": pg_code,
        },
    )


def test_owner_signup_creates_pg_and_hashes_password(client: TestClient):
    data = _signup_owner(client)
    assert data["user"]["role"] == "owner"
    assert data["user"]["status"] == "active"
    assert "password_hash" not in data["user"]

    # Confirm password is stored hashed in DB
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "owner1@example.com").first()
        assert user is not None
        assert user.password_hash != "StrongPassword123"
        assert user.password_hash.startswith("$2")
    finally:
        db.close()

    code = _get_pg_code(client, data["access_token"])
    assert code.startswith("EG-")


def test_resident_signup_rejects_invalid_and_expired_codes(client: TestClient):
    owner_data = _signup_owner(client)
    code = _get_pg_code(client, owner_data["access_token"])

    # Invalid code rejected
    bad_resp = _signup_resident(client, "EG-WRONG1")
    assert bad_resp.status_code == 400
    assert "Invalid PG code" in bad_resp.json()["detail"]

    # Expire the PG code in DB and verify signup is rejected
    db = SessionLocal()
    try:
        pg = db.query(PG).filter(PG.join_code == code).first()
        pg.join_code_expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()

    expired_resp = _signup_resident(client, code)
    assert expired_resp.status_code == 400
    assert "expired" in expired_resp.json()["detail"].lower()


def test_regenerate_pg_code_invalidates_old_code(client: TestClient):
    owner_data = _signup_owner(client)
    headers = {"Authorization": f"Bearer {owner_data['access_token']}"}
    old_code = _get_pg_code(client, owner_data["access_token"])

    regen = client.post(
        "/api/owner/pg/regenerate-code",
        headers=headers,
        json={"expires_in_days": 7},
    )
    assert regen.status_code == 200
    new_code = regen.json()["join_code"]
    assert new_code != old_code
    assert regen.json()["join_code_expires_at"] is not None

    # Old code no longer works; new code works (case-insensitive)
    assert _signup_resident(client, old_code).status_code == 400
    ok_resp = _signup_resident(client, new_code.lower())
    assert ok_resp.status_code == 201
    assert ok_resp.json()["user"]["status"] == "pending"


def test_approval_lifecycle_and_rbac(client: TestClient):
    owner_data = _signup_owner(client)
    owner_headers = {"Authorization": f"Bearer {owner_data['access_token']}"}
    code = _get_pg_code(client, owner_data["access_token"])

    res_resp = _signup_resident(client, code)
    assert res_resp.status_code == 201
    resident = res_resp.json()["user"]
    res_headers = {"Authorization": f"Bearer {res_resp.json()['access_token']}"}
    assert resident["status"] == "pending"

    # Pending resident can read /auth/me to see their status screen
    me = client.get("/api/auth/me", headers=res_headers)
    assert me.status_code == 200
    assert me.json()["status"] == "pending"

    # Pending resident cannot access owner routes
    assert client.get("/api/owner/residents", headers=res_headers).status_code == 403

    # Owner approves resident -> status becomes active
    approve = client.post(
        f"/api/owner/residents/{resident['id']}/approve", headers=owner_headers
    )
    assert approve.status_code == 200
    assert approve.json()["resident"]["status"] == "active"

    # Approved resident STILL cannot access owner routes
    assert client.get("/api/owner/pg", headers=res_headers).status_code == 403

    # Owner removes resident -> status becomes removed
    remove = client.post(
        f"/api/owner/residents/{resident['id']}/remove", headers=owner_headers
    )
    assert remove.status_code == 200
    assert remove.json()["resident"]["status"] == "removed"

    # Rejecting a second resident works
    res2 = _signup_resident(
        client, code, email="karthik@example.com", name="Karthik N", room_number="102"
    ).json()["user"]
    reject = client.post(
        f"/api/owner/residents/{res2['id']}/reject", headers=owner_headers
    )
    assert reject.status_code == 200
    assert reject.json()["resident"]["status"] == "rejected"


def test_owner_cannot_access_other_pg_residents(client: TestClient):
    owner1 = _signup_owner(client, email="o1@example.com", pg_name="PG One")
    owner2 = _signup_owner(client, email="o2@example.com", pg_name="PG Two")

    code1 = _get_pg_code(client, owner1["access_token"])
    res1 = _signup_resident(client, code1, email="r1@example.com").json()["user"]

    owner2_headers = {"Authorization": f"Bearer {owner2['access_token']}"}
    # Owner 2 sees empty resident list
    assert client.get("/api/owner/residents", headers=owner2_headers).json() == []
    # Owner 2 gets 404 when trying to approve PG One's resident
    cross_approve = client.post(
        f"/api/owner/residents/{res1['id']}/approve", headers=owner2_headers
    )
    assert cross_approve.status_code == 404


def test_login_rate_limiting(client: TestClient):
    _signup_owner(client, email="rate@example.com")

    for _ in range(5):
        bad = client.post(
            "/api/auth/login",
            json={"email": "rate@example.com", "password": "wrong-password"},
        )
        assert bad.status_code == 401

    # 6th attempt within the window must be blocked with HTTP 429
    blocked = client.post(
        "/api/auth/login",
        json={"email": "rate@example.com", "password": "wrong-password"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_unauthenticated_requests_rejected(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/owner/pg").status_code == 401
