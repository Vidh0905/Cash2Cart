from fastapi.testclient import TestClient

from app import services
from app.main import app

c = TestClient(app)

PASSWORD = "StrongPass123!"


def _signup(email):
    response = c.post(
        "/api/signup",
        json={"email": email, "password": PASSWORD},
    )

    assert response.status_code == 200, response.text

    return {"Authorization": "Bearer " + response.json()["token"]}


def test_auth_required():
    assert c.get("/api/dashboard").status_code == 401

    assert (
        c.get(
            "/api/dashboard",
            headers={"Authorization": "Bearer bad"},
        ).status_code
        == 401
    )


def test_signup_login_validation():
    _signup("a-api@x.com")

    # Duplicate account.
    duplicate = c.post(
        "/api/signup",
        json={"email": "A-api@x.com", "password": PASSWORD},
    )

    assert duplicate.status_code == 409

    # Invalid email.
    invalid_email = c.post(
        "/api/signup",
        json={"email": "nope", "password": PASSWORD},
    )

    assert invalid_email.status_code == 422

    # Too short.
    short_password = c.post(
        "/api/signup",
        json={"email": "b-api@x.com", "password": "short"},
    )

    assert short_password.status_code == 422

    # Does not meet new password complexity requirements.
    weak_password = c.post(
        "/api/signup",
        json={"email": "c-api@x.com", "password": "password12345"},
    )

    assert weak_password.status_code == 422

    # Wrong password.
    wrong_login = c.post(
        "/api/login",
        json={"email": "a-api@x.com", "password": "wrongpass1"},
    )

    assert wrong_login.status_code == 401

    # Correct password.
    correct_login = c.post(
        "/api/login",
        json={"email": "a-api@x.com", "password": PASSWORD},
    )

    assert correct_login.status_code == 200


def test_legacy_weak_password_users_can_still_login():
    # Simulate a user created before the stronger signup rules.
    services.new_user("legacy-api@x.com", "password123")

    response = c.post(
        "/api/login",
        json={
            "email": "legacy-api@x.com",
            "password": "password123",
        },
    )

    assert response.status_code == 200


def test_tenant_isolation():
    a = _signup("iso-a-api@x.com")
    b = _signup("iso-b-api@x.com")

    assert c.post("/api/demo", headers=a).status_code == 200
    assert c.get("/api/dashboard", headers=a).status_code == 200

    assert c.get("/api/dashboard", headers=b).status_code == 409

    assert c.get(
        "/api/status",
        headers=b,
    ).json() == {
        "sales": False,
        "inventory": False,
        "expenses": False,
        "stock_history": False,
        "products": False,
    }


def test_upload_validation_and_limit():
    headers = _signup("upload-api@x.com")

    invalid = c.post(
        "/api/upload/sales",
        headers=headers,
        files={
            "file": (
                "s.csv",
                b"a,b\n1,2\n",
            )
        },
    )

    assert invalid.status_code == 422

    big = b"x" * (5 * 1024 * 1024 + 10)

    oversized = c.post(
        "/api/upload/sales",
        headers=headers,
        files={
            "file": (
                "large.csv",
                big,
            )
        },
    )

    assert oversized.status_code == 413


def test_email_alerts_endpoint():
    c = TestClient(app)
    assert c.post("/api/guest").status_code == 200
    r = c.post("/api/alerts/email")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert c.get("/api/backtest").status_code == 404
