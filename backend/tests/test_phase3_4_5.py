"""
Tests for Phases 3, 4, and 5:
- SUS survey score formula & duplicate prevention
- Owner dashboard & impact metrics (scoped to owner's PG)
- Escalation rules (non-hygiene, resolved, serious, 3+ days unresolved, 3+ resident cluster)
- Owner notice -> grace period blocks report -> expired grace unlocks text & PDF report
- Saving FSSAI ticket number
- Demo reset endpoint respects DEMO_MODE flag
"""

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import SessionLocal
from app.models import Complaint
from app.routers.sus import calculate_sus_score


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_cors_preflight_allows_production_and_local_frontends(client: TestClient):
    for origin in (
        "https://frontend-eight-khaki-27.vercel.app",
        "http://localhost:5173",
    ):
        response = client.options(
            "/api/demo/status",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert {
            method.strip()
            for method in response.headers["access-control-allow-methods"].split(",")
        } >= {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"}
        allowed_headers = response.headers["access-control-allow-headers"].lower()
        assert "authorization" in allowed_headers
        assert "content-type" in allowed_headers


def test_cors_preflight_rejects_untrusted_frontend(client: TestClient):
    response = client.options(
        "/api/demo/status",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def _create_pg_with_residents(client: TestClient, count: int = 3, prefix: str = "pg1"):
    owner = client.post(
        "/api/auth/owner/signup",
        json={
            "name": "Owner",
            "email": f"{prefix}_owner@example.com",
            "phone": "9876543210",
            "password": "OwnerPassword123",
            "pg_name": f"{prefix.upper()} PG",
            "pg_address": "MG Road, Bengaluru",
        },
    ).json()
    o_headers = _auth(owner["access_token"])
    code = client.get("/api/owner/pg", headers=o_headers).json()["join_code"]

    residents = []
    for i in range(1, count + 1):
        res = client.post(
            "/api/auth/resident/signup",
            json={
                "name": f"Res {i}",
                "room_number": f"10{i}",
                "phone": f"912345670{i}",
                "email": f"{prefix}_r{i}@example.com",
                "password": "ResidentPassword123",
                "pg_code": code,
            },
        ).json()
        rid = res["user"]["id"]
        client.post(f"/api/owner/residents/{rid}/approve", headers=o_headers)
        residents.append({"id": rid, "headers": _auth(res["access_token"])})
    return o_headers, residents


def test_sus_score_formula_and_endpoints(client: TestClient):
    # Textbook exact checks
    assert calculate_sus_score([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]) == 100.0
    assert calculate_sus_score([1, 5, 1, 5, 1, 5, 1, 5, 1, 5]) == 0.0
    assert calculate_sus_score([3] * 10) == 50.0
    assert calculate_sus_score([4, 2, 5, 1, 4, 2, 5, 2, 4, 1]) == 85.0

    o_headers, residents = _create_pg_with_residents(client, count=2, prefix="sus")
    r1 = residents[0]["headers"]

    # Resident submits SUS
    sub = client.post(
        "/api/sus",
        headers=r1,
        json={"answers": [4, 2, 4, 2, 4, 2, 4, 2, 4, 2]},
    )
    assert sub.status_code == 201
    assert sub.json()["score"] == 75.0
    assert sub.json()["grade"] == "Good"

    # Duplicate rejected
    assert (
        client.post(
            "/api/sus", headers=r1, json={"answers": [3] * 10}
        ).status_code
        == 409
    )

    # Owner summary shows avg 75.0
    summary = client.get("/api/sus/summary", headers=o_headers).json()
    assert summary["response_count"] == 1
    assert summary["average_score"] == 75.0


def test_owner_dashboard_and_impact_metrics(client: TestClient):
    o_headers, residents = _create_pg_with_residents(client, count=4, prefix="dash")
    today = datetime.now(timezone.utc).date().isoformat()

    # Resident 1 rates breakfast & lunch; Resident 2 raises a complaint and owner resolves it
    client.post(
        "/api/ratings",
        headers=residents[0]["headers"],
        json={"menu_date": today, "meal_type": "breakfast", "stars": 4},
    )
    client.post(
        "/api/ratings",
        headers=residents[0]["headers"],
        json={"menu_date": today, "meal_type": "lunch", "stars": 2},
    )
    cid = client.post(
        "/api/complaints",
        headers=residents[1]["headers"],
        json={"category": "food_quality", "severity": "minor", "description": "Rice was undercooked today."},
    ).json()["id"]
    client.patch(f"/api/complaints/{cid}/status", headers=o_headers, json={"status": "resolved"})

    dash = client.get("/api/owner/dashboard", headers=o_headers).json()
    assert dash["total_ratings"] == 2
    assert dash["overall_avg_rating"] == 3.0
    assert dash["resolved_complaints"] == 1
    assert len(dash["trend_14_days"]) == 14
    assert len(dash["rating_distribution"]) == 5

    impact = client.get("/api/owner/impact", headers=o_headers).json()
    # 2 out of 4 residents were active this week (50%)
    assert impact["weekly_active_residents"] == 2
    assert impact["total_approved_residents"] == 4
    assert impact["weekly_active_percent"] == 50.0
    assert impact["avg_resolution_hours"] is not None


def test_escalation_rules_grace_period_pdf_and_ticket(client: TestClient):
    o_headers, residents = _create_pg_with_residents(client, count=3, prefix="esc")
    r1, r2, r3 = [r["headers"] for r in residents]

    # 1. Non-hygiene serious complaint is NOT eligible
    non_hygiene = client.post(
        "/api/complaints",
        headers=r1,
        json={"category": "service", "severity": "serious", "description": "Late dinner counter opening by one hour."},
    ).json()
    assert non_hygiene["escalation"]["eligible"] is False

    # 2. Fresh minor hygiene complaint is NOT eligible yet
    h1 = client.post(
        "/api/complaints",
        headers=r1,
        json={"category": "hygiene", "severity": "minor", "description": "Water area floor is slippery and wet."},
    ).json()
    assert h1["escalation"]["eligible"] is False

    # 3. Age h1 by 4 days -> unlocks via "unresolved >= 3 days"
    db = SessionLocal()
    try:
        c = db.query(Complaint).filter(Complaint.id == h1["id"]).first()
        c.created_at = datetime.now(timezone.utc) - timedelta(days=4)
        db.commit()
    finally:
        db.close()

    h1_aged = client.get(f"/api/complaints/{h1['id']}", headers=r1).json()
    assert h1_aged["escalation"]["eligible"] is True
    assert h1_aged["escalation"]["stage"] == "ready_for_notice"

    # 4. Two more distinct residents file hygiene complaints -> triggers 3+ cluster rule!
    client.post(
        "/api/complaints",
        headers=r2,
        json={"category": "hygiene", "severity": "minor", "description": "Unwashed spoons found in dining tray."},
    )
    h3 = client.post(
        "/api/complaints",
        headers=r3,
        json={"category": "hygiene", "severity": "minor", "description": "No soap available at kitchen wash basin."},
    ).json()
    assert h3["escalation"]["eligible"] is True
    assert h3["escalation"]["affected_residents_count"] == 3
    assert any("different residents" in r for r in h3["escalation"]["reasons"])

    # 5. Send notice -> enters grace_period -> report BLOCKED until grace expires
    notice = client.post(f"/api/complaints/{h1['id']}/escalation/notice", headers=r1).json()
    assert notice["stage"] == "grace_period"
    assert notice["can_generate_report"] is False
    assert client.get(f"/api/complaints/{h1['id']}/escalation/report", headers=r1).status_code == 400

    # Expire grace period -> text report & PDF unlock!
    db = SessionLocal()
    try:
        c = db.query(Complaint).filter(Complaint.id == h1["id"]).first()
        c.grace_period_ends_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.commit()
    finally:
        db.close()

    report = client.get(f"/api/complaints/{h1['id']}/escalation/report", headers=r1)
    assert report.status_code == 200
    body = report.json()
    assert "foscos.fssai.gov.in/consumergrievance" in body["report_text"]
    assert "1800112100" in body["report_text"]
    assert "does NOT submit complaints automatically" in body["disclaimer"]

    pdf_resp = client.get(f"/api/complaints/{h1['id']}/escalation/report.pdf", headers=r1)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    # 6. Resident records FSSAI ticket number -> visible on complaint for owner too
    ticket = client.post(
        f"/api/complaints/{h1['id']}/escalation/ticket",
        headers=r1,
        json={"ticket_number": "FSSAI-2026-99881"},
    )
    assert ticket.status_code == 200
    assert ticket.json()["escalation_ticket_number"] == "FSSAI-2026-99881"

    owner_view = client.get(f"/api/complaints/{h1['id']}", headers=o_headers).json()
    assert owner_view["escalation"]["escalation_ticket_number"] == "FSSAI-2026-99881"

    # 7. Resolving the complaint disables escalation
    client.patch(f"/api/complaints/{h1['id']}/status", headers=o_headers, json={"status": "resolved"})
    resolved_view = client.get(f"/api/complaints/{h1['id']}", headers=r1).json()
    assert resolved_view["escalation"]["eligible"] is False


def test_demo_reset_respects_demo_mode(client: TestClient, monkeypatch):
    # Enabled when DEMO_MODE=true
    monkeypatch.setenv("DEMO_MODE", "true")
    get_settings.cache_clear()
    assert client.get("/api/demo/status").json()["demo_mode"] is True
    reset_ok = client.post("/api/demo/reset")
    assert reset_ok.status_code == 200
    assert reset_ok.json()["summary"]["residents"] == 20

    # Disabled when DEMO_MODE=false
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    assert client.get("/api/demo/status").json()["demo_mode"] is False
    assert client.post("/api/demo/reset").status_code == 403


def test_health_and_database_url_normalization(client: TestClient):
    from app.config import _normalize_database_url

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    assert _normalize_database_url(None) == "sqlite:///./eatgood.db"
    assert _normalize_database_url("") == "sqlite:///./eatgood.db"
    assert (
        _normalize_database_url("postgres://user:pass@db.neon.tech/eatgood?sslmode=require")
        == "postgresql://user:pass@db.neon.tech/eatgood?sslmode=require"
    )
