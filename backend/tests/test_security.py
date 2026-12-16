import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import auth, ratelimit
from app.main import app

c = TestClient(app)

PASSWORD = "StrongPass123!"


def _signup(email):
    r = c.post(
        "/api/signup",
        json={"email": email, "password": PASSWORD},
    )
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


class _Req:
    def __init__(self, ip, fwd=None):
        self.headers = {"x-forwarded-for": fwd} if fwd else {}
        self.client = type("C", (), {"host": ip})()


def test_spoofed_forwarded_for_does_not_bypass_limiter():
    lim = ratelimit.Limiter(2, 60, "t", enabled=True)

    lim(_Req("1.1.1.1", "9.9.9.1"))
    lim(_Req("1.1.1.1", "9.9.9.2"))

    with pytest.raises(HTTPException) as e:
        lim(_Req("1.1.1.1", "9.9.9.3"))

    assert e.value.status_code == 429


def test_login_unknown_and_wrong_password_same_answer():
    _signup("known-security@x.com")

    known = c.post(
        "/api/login",
        json={"email": "known-security@x.com", "password": "wrongpass12"},
    )

    unknown = c.post(
        "/api/login",
        json={"email": "ghost-security@x.com", "password": "wrongpass12"},
    )

    assert known.status_code == unknown.status_code == 401
    assert known.json()["message"] == unknown.json()["message"]


def test_dummy_hash_is_valid_scrypt():
    assert auth.check_pw("not-a-real-password", auth.DUMMY_HASH)


def test_bad_origin_blocked_good_origin_allowed():
    body = {
        "email": "origin-security@x.com",
        "password": PASSWORD,
    }

    bad = c.post(
        "/api/signup",
        json=body,
        headers={"Origin": "https://evil.example"},
    )

    good = c.post(
        "/api/signup",
        json=body,
        headers={"Origin": "http://localhost:3000"},
    )

    assert bad.status_code == 403
    assert good.status_code == 200


def test_error_shape_and_request_id():
    client = TestClient(app)

    r = client.get("/api/dashboard")

    assert r.status_code == 401

    body = r.json()

    assert body["code"] == "http_401"
    assert body["message"]
    assert body["detail"] == body["message"]
    assert r.headers["x-request-id"] == body["request_id"]

    invalid = client.post(
        "/api/signup",
        json={"email": "a@x.com", "password": "x"},
    )

    assert invalid.status_code == 422
    assert invalid.json()["code"] == "validation_error"
    assert isinstance(invalid.json()["detail"], list)


def test_logout_revokes_bearer_token():
    client = TestClient(app)

    signup = client.post(
        "/api/signup",
        json={
            "email": "logout-security@x.com",
            "password": PASSWORD,
        },
    )

    assert signup.status_code == 200

    token = signup.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/me", headers=headers).status_code == 200

    logout = client.post("/api/logout", headers=headers)

    assert logout.status_code == 200
    assert logout.json() == {"ok": True}

    # Old bearer token must no longer work.
    assert client.get("/api/me", headers=headers).status_code == 401


def test_delete_account_removes_everything():
    headers = _signup("bye-security@x.com")

    assert c.post("/api/demo", headers=headers).status_code == 200

    deleted = c.delete("/api/account", headers=headers)

    assert deleted.status_code == 200

    login = c.post(
        "/api/login",
        json={
            "email": "bye-security@x.com",
            "password": PASSWORD,
        },
    )

    assert login.status_code == 401


def test_health_ready():
    assert c.get("/health/ready").json() == {
        "ok": True,
        "db": True,
    }


def test_sku_detail_has_explanation():
    headers = _signup("explain-security@x.com")

    c.post("/api/demo", headers=headers)

    sku = c.get(
        "/api/dashboard",
        headers=headers,
    ).json()["inventory"][0]["sku"]

    response = c.get(
        f"/api/sku/{sku}",
        headers=headers,
    )

    assert response.status_code == 200

    explanation = response.json()["explain"]

    assert len(explanation["weekday_index"]) == 7
    assert explanation["confidence"] in ("high", "medium", "low")
    assert explanation["text"]


def test_proxy_hops_picks_client_behind_two_proxies(monkeypatch):
    from app import settings

    monkeypatch.setenv("TRUST_PROXY", "true")
    monkeypatch.setenv("PROXY_HOPS", "2")
    settings.get_settings.cache_clear()
    try:
        lim = ratelimit.Limiter(1, 60, "t", enabled=True)
        # client, vercel-ip appended by Render: client is 2nd from the end
        assert lim._ip(_Req("10.0.0.1", "7.7.7.7, 76.76.1.1")) == "7.7.7.7"
        # spoofed extra hop from the client does not change who we count
        assert lim._ip(_Req("10.0.0.1", "6.6.6.6, 7.7.7.7, 76.76.1.1")) == "7.7.7.7"
    finally:
        settings.get_settings.cache_clear()


def test_prod_requires_database_url(monkeypatch):
    from app import settings

    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("JWT_SECRET", "x" * 40)
    monkeypatch.setenv("DATABASE_URL", "")
    settings.get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="DATABASE_URL"):
            settings.get_settings()
    finally:
        settings.get_settings.cache_clear()
