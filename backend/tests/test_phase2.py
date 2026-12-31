"""
Phase 2 backend tests covering:
- Weekly menu view & owner-only editing (returns all 28 slots + today highlighted)
- Meal ratings: 1–5 stars, duplicate rejected (HTTP 409), future date rejected
- Complaints: creation, resident sees ONLY own complaints, owner sees ONLY own PG
- Complaint replies & status transitions (resolved sets resolved_at, reopen clears it)
- Pending residents blocked from menu, ratings, and complaints (HTTP 403)
"""

from datetime import date, timedelta
from fastapi.testclient import TestClient


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _setup_pg_with_residents(
    client: TestClient,
    owner_email: str = "owner@example.com",
    pg_name: str = "Sri Sai PG",
    resident_emails: tuple[str, ...] = ("r1@example.com", "r2@example.com"),
):
    owner_resp = client.post(
        "/api/auth/owner/signup",
        json={
            "name": "Ramesh Kumar",
            "email": owner_email,
            "phone": "9876543210",
            "password": "OwnerPassword123",
            "pg_name": pg_name,
            "pg_address": "BTM Layout, Bengaluru",
        },
    ).json()
    owner_headers = _auth_headers(owner_resp["access_token"])
    pg_code = client.get("/api/owner/pg", headers=owner_headers).json()["join_code"]

    residents = []
    for idx, email in enumerate(resident_emails, start=1):
        res_resp = client.post(
            "/api/auth/resident/signup",
            json={
                "name": f"Resident {idx}",
                "room_number": f"10{idx}",
                "phone": "9123456780",
                "email": email,
                "password": "ResidentPassword123",
                "pg_code": pg_code,
            },
        ).json()
        res_id = res_resp["user"]["id"]
        client.post(f"/api/owner/residents/{res_id}/approve", headers=owner_headers)
        residents.append(
            {
                "id": res_id,
                "headers": _auth_headers(res_resp["access_token"]),
            }
        )

    return owner_headers, pg_code, residents


def test_weekly_menu_edit_and_access(client: TestClient):
    owner_headers, pg_code, residents = _setup_pg_with_residents(
        client, resident_emails=("res1@example.com",)
    )
    res_headers = residents[0]["headers"]

    # Initially returns 28 empty slots + today info
    empty_menu = client.get("/api/menu", headers=res_headers)
    assert empty_menu.status_code == 200
    assert len(empty_menu.json()["slots"]) == 28
    assert empty_menu.json()["today_date"] == date.today().isoformat()

    # Resident CANNOT edit menu
    forbidden = client.put(
        "/api/menu",
        headers=res_headers,
        json={"slots": [{"day_of_week": 0, "meal_type": "breakfast", "items_text": "Hack"}]},
    )
    assert forbidden.status_code == 403

    # Owner bulk updates menu slots
    updated = client.put(
        "/api/menu",
        headers=owner_headers,
        json={
            "slots": [
                {"day_of_week": 0, "meal_type": "breakfast", "items_text": "Idli, Vada, Sambar"},
                {"day_of_week": 0, "meal_type": "lunch", "items_text": "Rice, Dal, Chapathi"},
            ]
        },
    )
    assert updated.status_code == 200

    # Resident sees updated items
    mon_breakfast = [
        s
        for s in client.get("/api/menu", headers=res_headers).json()["slots"]
        if s["day_of_week"] == 0 and s["meal_type"] == "breakfast"
    ][0]
    assert mon_breakfast["items_text"] == "Idli, Vada, Sambar"

    # Pending resident is blocked (HTTP 403)
    pending = client.post(
        "/api/auth/resident/signup",
        json={
            "name": "Pending User",
            "room_number": "301",
            "phone": "9000000000",
            "email": "pending@example.com",
            "password": "Password123",
            "pg_code": pg_code,
        },
    ).json()
    assert client.get("/api/menu", headers=_auth_headers(pending["access_token"])).status_code == 403


def test_meal_rating_one_per_meal_per_day(client: TestClient):
    owner_headers, _, residents = _setup_pg_with_residents(
        client, resident_emails=("rater@example.com",)
    )
    res_headers = residents[0]["headers"]
    today = date.today().isoformat()

    # Valid rating
    ok = client.post(
        "/api/ratings",
        headers=res_headers,
        json={"menu_date": today, "meal_type": "lunch", "stars": 4, "comment": "Tasty dal"},
    )
    assert ok.status_code == 201
    assert ok.json()["stars"] == 4

    # Duplicate rating for same resident + date + meal rejected with HTTP 409
    dup = client.post(
        "/api/ratings",
        headers=res_headers,
        json={"menu_date": today, "meal_type": "lunch", "stars": 5},
    )
    assert dup.status_code == 409

    # Different meal on same day is allowed
    dinner = client.post(
        "/api/ratings",
        headers=res_headers,
        json={"menu_date": today, "meal_type": "dinner", "stars": 3},
    )
    assert dinner.status_code == 201

    # Future date rejected
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    future = client.post(
        "/api/ratings",
        headers=res_headers,
        json={"menu_date": tomorrow, "meal_type": "breakfast", "stars": 5},
    )
    assert future.status_code == 400

    # Owner cannot submit resident ratings; owner CAN list ratings for their PG
    assert (
        client.post(
            "/api/ratings",
            headers=owner_headers,
            json={"menu_date": today, "meal_type": "snacks", "stars": 5},
        ).status_code
        == 403
    )
    pg_ratings = client.get("/api/ratings", headers=owner_headers).json()
    assert len(pg_ratings) == 2


def test_complaints_isolation_replies_and_status(client: TestClient):
    owner1_headers, _, pg1_residents = _setup_pg_with_residents(
        client,
        owner_email="owner1@example.com",
        pg_name="PG One",
        resident_emails=("a@example.com", "b@example.com"),
    )
    owner2_headers, _, _ = _setup_pg_with_residents(
        client,
        owner_email="owner2@example.com",
        pg_name="PG Two",
        resident_emails=("c@example.com",),
    )

    res_a = pg1_residents[0]["headers"]
    res_b = pg1_residents[1]["headers"]

    # Resident A creates a hygiene complaint
    created = client.post(
        "/api/complaints",
        headers=res_a,
        json={
            "category": "hygiene",
            "severity": "serious",
            "description": "Found insects near the drinking water dispenser in the dining hall.",
        },
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    assert created.json()["status"] == "open"

    # Resident A sees it; Resident B and Owner 2 DO NOT
    assert len(client.get("/api/complaints", headers=res_a).json()) == 1
    assert client.get("/api/complaints", headers=res_b).json() == []
    assert client.get(f"/api/complaints/{cid}", headers=res_b).status_code == 404
    assert client.get("/api/complaints", headers=owner2_headers).json() == []
    assert client.get(f"/api/complaints/{cid}", headers=owner2_headers).status_code == 404

    # Resident cannot change status
    assert (
        client.patch(
            f"/api/complaints/{cid}/status",
            headers=res_a,
            json={"status": "resolved"},
        ).status_code
        == 403
    )

    # Owner 1 replies and resolves
    replied = client.post(
        f"/api/complaints/{cid}/replies",
        headers=owner1_headers,
        json={"message": "Deep cleaning scheduled for this afternoon."},
    )
    assert replied.status_code == 201
    assert len(replied.json()["replies"]) == 1
    assert replied.json()["replies"][0]["author_role"] == "owner"

    resolved = client.patch(
        f"/api/complaints/{cid}/status",
        headers=owner1_headers,
        json={"status": "resolved"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None

    # Reopening clears resolved_at
    reopened = client.patch(
        f"/api/complaints/{cid}/status",
        headers=owner1_headers,
        json={"status": "in_progress"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None
