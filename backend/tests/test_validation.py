from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)


def _login(email: str) -> dict:
    r = c.post("/api/signup", json={"email": email, "password": "StrongPass123!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_negative_ordering_cost_is_rejected_not_500():
    h = _login("val1@example.com")
    c.post("/api/demo", headers=h)
    r = c.get("/api/dashboard?ordering_cost=-5", headers=h)
    assert r.status_code == 422


def test_bad_holding_rate_and_cash_are_rejected():
    h = _login("val2@example.com")
    c.post("/api/demo", headers=h)
    assert c.get("/api/dashboard?holding_rate=-1", headers=h).status_code == 422
    assert c.get("/api/dashboard?opening_cash=-100", headers=h).status_code == 422
    assert c.get("/api/insights?ordering_cost=0", headers=h).status_code == 422


def test_normal_params_still_work():
    h = _login("val3@example.com")
    c.post("/api/demo", headers=h)
    r = c.get("/api/dashboard?ordering_cost=800&holding_rate=0.25&opening_cash=500000", headers=h)
    assert r.status_code == 200


def test_cannot_register_guest_pattern_email():
    r = c.post("/api/signup", json={"email": "guest-abc123@demo.local", "password": "StrongPass123!"})
    assert r.status_code == 422
