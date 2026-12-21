from fastapi.testclient import TestClient

from app.main import app
from app.settings import get_settings

client = TestClient(app)

CREDS = {"email": "cookieonly@example.com", "password": "Str0ng!Passw0rd"}


def test_login_has_no_token_in_body_by_default(monkeypatch):
    monkeypatch.setattr(get_settings(), "expose_token", False)

    signup = client.post("/api/signup", json=CREDS)
    assert signup.status_code == 200
    assert "token" not in signup.json()
    assert signup.cookies.get("c2c_token")

    login = client.post("/api/login", json=CREDS)
    assert login.status_code == 200
    assert "token" not in login.json()
    assert login.json()["email"] == CREDS["email"]


def test_guest_has_no_token_in_body_by_default(monkeypatch):
    monkeypatch.setattr(get_settings(), "expose_token", False)

    response = client.post("/api/guest")
    assert response.status_code == 200
    assert "token" not in response.json()


def test_cookie_alone_authenticates(monkeypatch):
    monkeypatch.setattr(get_settings(), "expose_token", False)

    guest_client = TestClient(app)
    assert guest_client.post("/api/guest").status_code == 200

    me = guest_client.get("/api/me")
    assert me.status_code == 200


def test_token_in_body_when_enabled(monkeypatch):
    monkeypatch.setattr(get_settings(), "expose_token", True)

    response = client.post("/api/guest")
    assert response.status_code == 200
    assert response.json()["token"]
