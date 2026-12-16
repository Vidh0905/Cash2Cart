import io

from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)
PASSWORD = "StrongPass123!"


def _signup(email):
    r = c.post("/api/signup", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_insights_plain_language_no_scores():
    h = _signup("insights@x.com")
    c.post("/api/demo", headers=h)
    r = c.get("/api/insights", headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    for k in (
        "story",
        "best_sellers",
        "growing",
        "falling",
        "slow_stock",
        "weekdays",
        "monthly",
        "expenses",
        "hard_to_predict",
    ):
        assert k in d
    assert len(d["weekdays"]) == 7 and d["story"]
    assert "wape" not in r.text.lower() and "mape" not in r.text.lower()


def test_dashboard_has_history_days_and_plain_actions():
    h = _signup("plain@x.com")
    c.post("/api/demo", headers=h)
    d = c.get("/api/dashboard", headers=h).json()
    assert d["meta"]["history_days"] >= 56
    assert all("SKU" not in a["text"] or "units of" in a["text"] for a in d["actions"])


def _make_pdf(rows):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

    buf = io.BytesIO()
    t = Table(rows)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    SimpleDocTemplate(buf, pagesize=A4).build([t])
    return buf.getvalue()


def test_pdf_table_upload():
    import pandas as pd

    days = pd.date_range("2025-01-01", periods=70)
    rows = [["Date", "Item", "Qty", "Price"]]
    for i, d in enumerate(days):
        rows.append([d.strftime("%Y-%m-%d"), "A100", str(2 + i % 3), "Rs 1,250.00"])
    h = _signup("pdf@x.com")
    r = c.post("/api/upload/sales", files={"file": ("invoices.pdf", _make_pdf(rows), "application/pdf")}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["rows"] == 70


def test_pdf_without_table_gives_friendly_error():
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    cv = canvas.Canvas(buf)
    cv.drawString(100, 750, "just text, no table")
    cv.save()
    h = _signup("pdf2@x.com")
    r = c.post("/api/upload/sales", files={"file": ("x.pdf", buf.getvalue(), "application/pdf")}, headers=h)
    assert r.status_code == 422
    assert "CSV or Excel" in r.json()["detail"]
