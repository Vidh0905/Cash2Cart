import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth, cashflow, db, forecast, ingest, ratelimit, sample
from app.main import app

c = TestClient(app)

PASSWORD = "StrongPass123!"
RESET_PASSWORD = "NewStrongPass123!"
SECOND_RESET_PASSWORD = "AnotherStrongPass123!"


def _hdr(email):
    response = c.post(
        "/api/signup",
        json={
            "email": email,
            "password": PASSWORD,
        },
    )

    assert response.status_code == 200, response.text

    return {"Authorization": "Bearer " + response.json()["token"]}


def test_upload_happy_path():
    headers = _hdr("happy-extra@x.com")

    sales, _, _ = sample.generate(n_skus=3, days=120)

    response = c.post(
        "/api/upload/sales",
        headers=headers,
        files={
            "file": (
                "s.csv",
                sales.to_csv(index=False).encode(),
            )
        },
    )

    assert response.status_code == 200, response.text

    report = response.json()["report"]

    assert response.json()["rows"] > 0
    assert report["rows_in"] >= report["rows_out"]

    assert (
        c.get(
            "/api/dashboard",
            headers=headers,
        ).status_code
        == 200
    )


def test_cookie_auth_and_logout():
    client = TestClient(app)

    signup = client.post(
        "/api/signup",
        json={
            "email": "cookie-extra@x.com",
            "password": PASSWORD,
        },
    )

    assert signup.status_code == 200
    assert "c2c_token" in signup.cookies

    old_token = signup.json()["token"]

    # Cookie authentication works.
    me = client.get("/api/me")

    assert me.status_code == 200
    assert me.json()["email"] == "cookie-extra@x.com"

    # Logout must revoke the cookie and bearer token.
    logout = client.post("/api/logout")

    assert logout.status_code == 200

    assert client.get("/api/me").status_code == 401

    assert (
        client.get(
            "/api/me",
            headers={"Authorization": f"Bearer {old_token}"},
        ).status_code
        == 401
    )


def test_reset_password_single_use_and_session_revocation():
    client = TestClient(app)

    signup = client.post(
        "/api/signup",
        json={
            "email": "reset-extra@x.com",
            "password": PASSWORD,
        },
    )

    assert signup.status_code == 200

    old_access_token = signup.json()["token"]

    with db.engine.connect() as connection:
        row = connection.execute(
            select(
                db.User.id,
                db.User.pw_hash,
            ).where(db.User.email == "reset-extra@x.com")
        ).first()

    assert row is not None

    reset_token = auth.reset_token(row.id, row.pw_hash)

    # First reset succeeds.
    first_reset = client.post(
        "/api/reset",
        json={
            "token": reset_token,
            "password": RESET_PASSWORD,
        },
    )

    assert first_reset.status_code == 200

    # Old reset token cannot be reused.
    second_reset = client.post(
        "/api/reset",
        json={
            "token": reset_token,
            "password": SECOND_RESET_PASSWORD,
        },
    )

    assert second_reset.status_code == 400

    # Old access token must be invalid after password reset.
    old_session = client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {old_access_token}"},
    )

    assert old_session.status_code == 401

    # New password works.
    login = client.post(
        "/api/login",
        json={
            "email": "reset-extra@x.com",
            "password": RESET_PASSWORD,
        },
    )

    assert login.status_code == 200

    # Reset token cannot be used as an access token.
    reset_as_access = client.get(
        "/api/me",
        headers={"Authorization": f"Bearer {reset_token}"},
    )

    assert reset_as_access.status_code == 401

    # Old password no longer works.
    old_password_login = client.post(
        "/api/login",
        json={
            "email": "reset-extra@x.com",
            "password": PASSWORD,
        },
    )

    assert old_password_login.status_code == 401


def test_limiter_blocks():
    lim = ratelimit.Limiter(2, 60, "t", enabled=True)

    class R:
        headers = {}
        client = type("C", (), {"host": "1.1.1.1"})()

    lim(R())
    lim(R())

    with pytest.raises(HTTPException) as e:
        lim(R())

    assert e.value.status_code == 429


def test_scenario_lowers_revenue():
    headers = _hdr("scenario-extra@x.com")

    assert c.post("/api/demo", headers=headers).status_code == 200

    base = c.get(
        "/api/dashboard",
        headers=headers,
    ).json()

    low = c.get(
        "/api/dashboard?sales_mult=0.5",
        headers=headers,
    ).json()

    assert low["summary"]["30"]["revenue"] < base["summary"]["30"]["revenue"]
    assert len(base["actions"]) >= 1


def test_po_moves_cash_earlier_not_total():
    sales_df, _, _ = sample.generate(n_skus=3, days=120)

    sales = ingest.clean("sales", sales_df)

    fc = forecast.forecast_all(sales, 60)
    prices = forecast.prices(sales)

    start = sales.date.max() + __import__("pandas").Timedelta(days=1)

    sku = max(
        fc,
        key=lambda key: fc[key]["fc"].sum(),
    )

    cost = float(prices.at[sku, "cost"])

    without_po = cashflow.project(
        sales,
        None,
        fc,
        prices,
        start,
        60,
        100000.0,
        5,
    )

    with_po = cashflow.project(
        sales,
        None,
        fc,
        prices,
        start,
        60,
        100000.0,
        5,
        [
            {
                "sku": sku,
                "qty": 5,
                "arrive": 3,
                "pay": 0,
            }
        ],
    )

    assert abs(with_po["po_total"] - 5 * cost) < 1

    assert without_po["balance"][0] - with_po["balance"][0] > 5 * cost - 2

    assert abs(without_po["balance"][-1] - with_po["balance"][-1]) < 3


def test_cashflow_zero_delay_short_horizon():
    sales_df, _, _ = sample.generate(n_skus=2, days=100)

    sales = ingest.clean("sales", sales_df)

    fc = forecast.forecast_all(sales, 30)

    cashflow_result = cashflow.project(
        sales,
        None,
        fc,
        forecast.prices(sales),
        sales.date.max(),
        30,
        0.0,
        0,
    )

    assert len(cashflow_result["balance"]) == 30
