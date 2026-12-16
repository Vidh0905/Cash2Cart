"""One-file upload (sales + expenses + stock) and Tally expenses."""

import io
from datetime import date, timedelta

import pandas as pd
from fastapi.testclient import TestClient

from app import combined, importers
from app.main import app

c = TestClient(app)
PW = "Passw0rd!long9"


def _auth(email):
    r = c.post("/api/signup", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _rows(n=90):
    start = date(2025, 1, 1)
    out = ["record_type,date,sku,name,quantity,unit_price,unit_cost,category,amount,current_stock,lead_time_days"]
    for i in range(n):
        out.append(f"sales,{(start + timedelta(days=i)).isoformat()},SKU1,Rice,{2 + i % 3},250,170,Grocery,,,")
    out.append("expense,2025-01-05,,,,,,rent,60000,,")
    out.append("expense,2025-02-05,,,,,,rent,60000,,")
    out.append("stock,,SKU1,Rice,,,,,,120,7")
    return "\n".join(out)


def test_split_record_type_column():
    parts = combined.split(_rows().encode(), "all.csv")
    assert set(parts) == {"sales", "expenses", "inventory"}
    assert len(parts["sales"]) == 90 and len(parts["expenses"]) == 2 and len(parts["inventory"]) == 1


def test_split_without_type_column_infers():
    raw = "date,sku,quantity,unit_price,amount,current_stock\n2025-01-01,A,2,10,,\n2025-01-02,,,,500,\n,A,,,,9\n"
    parts = combined.split(raw.encode(), "x.csv")
    assert set(parts) == {"sales", "expenses", "inventory"}


def test_split_multisheet_excel():
    buf = io.BytesIO()
    with pd.ExcelWriter(buf) as w:
        pd.DataFrame({"date": ["2025-01-01"], "sku": ["A"], "quantity": [1], "unit_price": [9]}).to_excel(
            w, sheet_name="Sales", index=False
        )
        pd.DataFrame({"date": ["2025-01-01"], "category": ["rent"], "amount": [5]}).to_excel(
            w, sheet_name="Expenses", index=False
        )
        pd.DataFrame({"sku": ["A"], "current_stock": [4]}).to_excel(w, sheet_name="Stock", index=False)
    parts = combined.split(buf.getvalue(), "book.xlsx")
    assert set(parts) == {"sales", "expenses", "inventory"}


def test_combined_end_to_end_and_keeps_missing_parts():
    h = _auth("comb1@x.com")
    r = c.post("/api/upload-combined?background=false", files={"file": ("all.csv", _rows().encode())}, headers=h)
    assert r.status_code == 200, r.text
    saved = r.json()["result"]["saved"]
    assert saved["sales"] == 90 and saved["expenses"] == 2 and saved["inventory"] == 1
    st = c.get("/api/status", headers=h).json()
    assert st["sales"] and st["expenses"] and st["inventory"]
    assert c.get("/api/dashboard", headers=h).status_code == 200
    only_exp = "record_type,date,category,amount\nexpense,2025-03-01,rent,1\n"
    r = c.post("/api/upload-combined?background=false", files={"file": ("e.csv", only_exp.encode())}, headers=h)
    assert r.status_code == 200, r.text
    assert c.get("/api/status", headers=h).json()["sales"]


def test_combined_bad_file_gives_friendly_error():
    h = _auth("comb2@x.com")
    r = c.post("/api/upload-combined?background=false", files={"file": ("x.csv", b"foo,bar\n1,2\n")}, headers=h)
    assert r.status_code == 422 and "record_type" in r.json()["detail"]


def test_template_downloads():
    assert "record_type" in c.get("/api/template-combined").text


def test_tally_payment_vouchers_become_expenses():
    xml = (
        "<ENVELOPE><BODY><DATA><TALLYMESSAGE>"
        '<VOUCHER VCHTYPE="Payment"><DATE>20250605</DATE>'
        "<ALLLEDGERENTRIES.LIST><LEDGERNAME>Office Rent</LEDGERNAME><ISDEEMEDPOSITIVE>Yes</ISDEEMEDPOSITIVE>"
        "<AMOUNT>-20000.00</AMOUNT></ALLLEDGERENTRIES.LIST>"
        "<ALLLEDGERENTRIES.LIST><LEDGERNAME>HDFC Bank</LEDGERNAME><ISDEEMEDPOSITIVE>No</ISDEEMEDPOSITIVE>"
        "<AMOUNT>20000.00</AMOUNT></ALLLEDGERENTRIES.LIST></VOUCHER>"
        "</TALLYMESSAGE></DATA></BODY></ENVELOPE>"
    )
    b = importers.parse("tally", xml.encode(), "daybook.xml")
    assert len(b.expenses) == 1 and b.expenses.iloc[0]["category"] == "Office Rent"
    assert b.expenses.iloc[0]["amount"] == 20000
