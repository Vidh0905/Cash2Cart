"""Part 1: Alembic migrations, background jobs, Tally / Flipkart / Amazon / Shopify importers, category."""

import io
from datetime import date, timedelta

import pandas as pd
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient

from app import db, importers, jobs, migrate, services
from app.main import app

c = TestClient(app)
PW = "StrongPass123!"


def _auth(email):
    r = c.post("/api/signup", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def _days(n=90, end=None):
    end = end or date(2025, 6, 30)
    return [end - timedelta(days=i) for i in range(n)][::-1]


# ------------------------------------------------------------------ alembic


def test_migrations_match_models_and_are_repeatable(tmp_path):
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    migrate.upgrade(engine=eng)
    migrate.upgrade(engine=eng)  # running twice is a no-op
    with eng.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), db.Base.metadata)
        version = conn.execute(sa.text("select version_num from alembic_version")).scalar()
    assert diff == [], diff
    assert version == migrate.current_head()


def test_legacy_database_without_alembic_is_upgraded(tmp_path):
    """A DB made by the old create_all() (no category column, no jobs table) must upgrade without data loss."""
    eng = sa.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with eng.begin() as conn:
        conn.execute(
            sa.text(
                "create table users (id integer primary key, email varchar(255) not null, "
                "pw_hash varchar(255) not null, created datetime, token_version integer not null default 0)"
            )
        )
        conn.execute(sa.text("insert into users (id, email, pw_hash) values (1, 'old@x.com', 'h')"))
        conn.execute(
            sa.text(
                "create table products (id integer primary key, user_id integer not null "
                "references users(id), sku varchar(100), name varchar(200), gst_rate float, moq float, "
                "pack_size float, lead_time_sd float, supplier varchar(200), supplier_phone varchar(30))"
            )
        )
        conn.execute(sa.text("insert into products (user_id, sku, name) values (1, 'A', 'Alpha')"))
    migrate.upgrade(engine=eng)
    insp = sa.inspect(eng)
    assert "category" in {col["name"] for col in insp.get_columns("products")}
    assert insp.has_table("jobs") and insp.has_table("sales")
    with eng.connect() as conn:
        assert conn.execute(sa.text("select name from products")).scalar() == "Alpha"


# ------------------------------------------------------------------ jobs


def test_job_runs_fails_and_is_private():
    h1, h2 = _auth("jobs1@x.com"), _auth("jobs2@x.com")
    csv = b"hello,world\n1,2\n"
    r = c.post("/api/upload/sales?background=true", files={"file": ("bad.csv", csv)}, headers=h1)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    jid = r.json()["id"]
    assert jobs.run_pending() >= 1
    j = c.get(f"/api/jobs/{jid}", headers=h1).json()
    assert j["status"] == "failed" and "missing" in j["error"]
    assert c.get(f"/api/jobs/{jid}", headers=h2).status_code == 404  # other users cannot see it
    assert [x["id"] for x in c.get("/api/jobs", headers=h1).json()] == [jid]


def test_background_upload_saves_data():
    h = _auth("jobs3@x.com")
    rows = ["date,sku,quantity,unit_price,unit_cost"]
    rows += [f"{d.isoformat()},S1,{2 + d.day % 3},100,60" for d in _days(90)]
    r = c.post("/api/upload/sales?background=true", files={"file": ("s.csv", "\n".join(rows).encode())}, headers=h)
    jid = r.json()["id"]
    jobs.run_pending()
    j = c.get(f"/api/jobs/{jid}", headers=h).json()
    assert j["status"] == "done" and j["result"]["rows"] == 90 and j["progress"] == 1.0
    assert c.get("/api/status", headers=h).json()["sales"] is True


def test_interrupted_job_is_requeued_and_blob_cleared():
    uid = services.new_user("jobs4@x.com", PW)
    jid = jobs.enqueue(
        uid, "upload", {"upload_kind": "expenses", "filename": "e.csv"}, blob=b"date,amount\n2025-01-01,5\n"
    )
    t = db.TABLES["jobs"]
    with db.engine.begin() as conn:
        conn.execute(t.update().where(t.c.id == jid).values(status="running"))
    assert jobs.recover() == 1
    jobs.run_pending()
    with db.engine.connect() as conn:
        row = conn.execute(sa.select(t.c.status, t.c.blob).where(t.c.id == jid)).first()
    assert row[0] == "done" and row[1] is None


def test_too_many_active_jobs_rejected():
    h = _auth("jobs5@x.com")
    for _ in range(5):
        assert (
            c.post(
                "/api/upload/expenses?background=true", files={"file": ("e.csv", b"date,amount\n")}, headers=h
            ).status_code
            == 200
        )
    r = c.post("/api/upload/expenses?background=true", files={"file": ("e.csv", b"date,amount\n")}, headers=h)
    assert r.status_code == 429
    jobs.run_pending()


# ------------------------------------------------------------------ importers: Tally


def _tally_xml(days):
    parts = []
    for i, d in enumerate(days):
        ds = d.strftime("%Y%m%d")
        parts.append(
            f'<TALLYMESSAGE><VOUCHER VCHTYPE="Sales" ACTION="Create"><DATE>{ds}</DATE>'
            f"<VOUCHERNUMBER>{i}</VOUCHERNUMBER><PARTYLEDGERNAME>Cash</PARTYLEDGERNAME>"
            "<ALLINVENTORYENTRIES.LIST><STOCKITEMNAME>Basmati Rice 5kg</STOCKITEMNAME>"
            f"<RATE>250.00/Nos</RATE><BILLEDQTY> {2 + i % 3} Nos</BILLEDQTY><AMOUNT>{250 * (2 + i % 3)}.00</AMOUNT>"
            "</ALLINVENTORYENTRIES.LIST></VOUCHER></TALLYMESSAGE>"
        )
    parts.append(
        '<TALLYMESSAGE><VOUCHER VCHTYPE="Purchase"><DATE>20250620</DATE><PARTYLEDGERNAME>Sharma Traders</PARTYLEDGERNAME>'
        "<ALLINVENTORYENTRIES.LIST><STOCKITEMNAME>Basmati Rice 5kg</STOCKITEMNAME><RATE>170.00/Nos</RATE>"
        "<BILLEDQTY>100 Nos</BILLEDQTY><AMOUNT>-17000.00</AMOUNT></ALLINVENTORYENTRIES.LIST></VOUCHER></TALLYMESSAGE>"
    )
    parts.append(
        '<TALLYMESSAGE><VOUCHER VCHTYPE="Sales"><DATE>20250601</DATE><ISCANCELLED>Yes</ISCANCELLED>'
        "<ALLINVENTORYENTRIES.LIST><STOCKITEMNAME>Ghost</STOCKITEMNAME><BILLEDQTY>9 Nos</BILLEDQTY>"
        "<AMOUNT>900</AMOUNT></ALLINVENTORYENTRIES.LIST></VOUCHER></TALLYMESSAGE>"
    )
    parts.append(
        '<TALLYMESSAGE><STOCKITEM NAME="Basmati Rice 5kg"><PARENT>Grocery</PARENT><CLOSINGBALANCE>42 Nos</CLOSINGBALANCE>'
        "<GSTDETAILS.LIST><STATEWISEDETAILS.LIST><RATEDETAILS.LIST><GSTRATEDUTYHEAD>Central Tax</GSTRATEDUTYHEAD>"
        "<GSTRATE> 2.5</GSTRATE></RATEDETAILS.LIST><RATEDETAILS.LIST><GSTRATEDUTYHEAD>State Tax</GSTRATEDUTYHEAD>"
        "<GSTRATE> 2.5</GSTRATE></RATEDETAILS.LIST></STATEWISEDETAILS.LIST></GSTDETAILS.LIST></STOCKITEM></TALLYMESSAGE>"
    )
    return (
        '<?xml version="1.0" encoding="UTF-16"?><ENVELOPE><BODY><IMPORTDATA><REQUESTDATA>'
        + "".join(parts)
        + "&#4;</REQUESTDATA></IMPORTDATA></BODY></ENVELOPE>"
    )


def test_tally_parse():
    b = importers.parse("auto", _tally_xml(_days(90)).encode("utf-8"), "daybook.xml")
    assert b.source == "tally"
    assert len(b.sales) == 90 and "Ghost" not in set(b.sales["sku"])  # cancelled voucher skipped
    assert b.sales["unit_price"].iloc[0] == 250
    assert round(b.sales["unit_cost"].iloc[0]) == 170  # cost from the purchase voucher
    assert b.sales["supplier"].iloc[0] == "Sharma Traders"
    row = b.products.iloc[0]
    assert row["category"] == "Grocery" and row["gst_rate"] == 5.0
    assert b.inventory.iloc[0]["current_stock"] == 42


def test_tally_rejects_bad_and_dangerous_xml():
    for bad in (b"<ENVELOPE><oops>", b"<ENVELOPE></ENVELOPE>"):
        try:
            importers.parse("tally", bad, "x.xml")
            raise AssertionError("should fail")
        except ValueError:
            pass
    bomb = b'<?xml version="1.0"?><!DOCTYPE a [<!ENTITY x "boom"><!ENTITY y "&x;&x;">]><ENVELOPE>&y;</ENVELOPE>'
    try:
        importers.parse("tally", bomb, "x.xml")
        raise AssertionError("entities must be refused")
    except ValueError as e:
        assert "not allowed" in str(e)


def test_tally_end_to_end_through_api():
    h = _auth("tally1@x.com")
    xml = _tally_xml(_days(90)).encode("utf-8")
    r = c.post("/api/import/tally?background=false", files={"file": ("daybook.xml", xml)}, headers=h)
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    assert res["saved"]["sales"] == 90 and res["saved"]["inventory"] == 1
    d = c.get("/api/dashboard", headers=h)
    assert d.status_code == 200
    row = d.json()["inventory"][0]
    assert row["name"] == "Basmati Rice 5kg" and row["category"] == "Grocery"


# ------------------------------------------------------------------ importers: marketplaces


def test_flipkart_csv():
    rows = ["Order ID,Order Item ID,SKU,Product,Quantity,Order Date,Order Status,Invoice Amount"]
    for i, d in enumerate(_days(70)):
        rows.append(
            f'OD{i},{i},"SKU:TSHIRT-M",Cotton Tee,{1 + i % 2},{d.strftime("%d-%m-%Y")},DELIVERED,{(1 + i % 2) * 399}'
        )
    rows.append("OD999,999,SKU:TSHIRT-M,Cotton Tee,5,01-06-2025,CANCELLED,1995")
    b = importers.parse("flipkart", "\n".join(rows).encode(), "orders.csv")
    assert len(b.sales) == 70 and set(b.sales["sku"]) == {"TSHIRT-M"}
    assert b.sales["unit_price"].iloc[0] == 399
    assert any("cancelled" in n for n in b.notes)
    assert importers.detect("\n".join(rows).encode(), "orders.csv") == "flipkart"


def test_amazon_all_orders_tsv_with_timezones():
    head = "amazon-order-id\tpurchase-date\torder-status\tsku\tproduct-name\tquantity\titem-price"
    rows = [head]
    for i, d in enumerate(_days(70)):
        rows.append(f"404-{i}\t{d.isoformat()}T20:30:00+00:00\tShipped\tMUG-01\tCoffee Mug\t{2}\t{598}")
    rows.append("404-x\t2025-06-01T10:00:00+00:00\tCancelled\tMUG-01\tCoffee Mug\t9\t900")
    raw = "\n".join(rows).encode()
    assert importers.detect(raw, "all_orders.txt") == "amazon"
    b = importers.parse("amazon", raw, "all_orders.txt")
    assert len(b.sales) == 70 and b.sales["unit_price"].iloc[0] == 299
    # 20:30 UTC is already the next morning in India, so every order moves one day later
    assert b.sales["date"].iloc[0].date() == _days(70)[0] + timedelta(days=1)


def test_amazon_mtr_refunds_become_negative():
    rows = ["Invoice Date,Sku,Quantity,Tax Exclusive Gross,Transaction Type,Item Description"]
    for i, d in enumerate(_days(60)):
        rows.append(f"{d.strftime('%d-%b-%Y')},MUG-01,2,400,Shipment,Mug")
    rows.append("10-Jun-2025,MUG-01,1,200,Refund,Mug")
    b = importers.parse("amazon", "\n".join(rows).encode(), "mtr.csv")
    assert (b.sales["quantity"] < 0).sum() == 1


def test_shopify_orders_fill_order_level_fields_and_skip_cancelled():
    head = "Name,Created at,Financial Status,Cancelled at,Lineitem quantity,Lineitem name,Lineitem price,Lineitem sku,Lineitem discount,Vendor"
    rows = [head]
    for i, d in enumerate(_days(70)):
        ts = d.strftime("%Y-%m-%d") + " 14:22:10 +0530"
        rows.append(f"#{1000 + i},{ts},paid,,1,Linen Shirt,1200.00,LS-1,200.00,Weaver Co")
        rows.append(f"#{1000 + i},,,,2,Socks,100.00,,0,Weaver Co")  # 2nd line: no created-at, no sku
    rows.append("#2000,2025-06-01 10:00:00 +0530,paid,2025-06-02 10:00:00 +0530,1,Linen Shirt,1200.00,LS-1,0,Weaver Co")
    b = importers.parse("shopify", "\n".join(rows).encode(), "orders_export.csv")
    assert len(b.sales) == 140
    shirt = b.sales[b.sales["sku"] == "LS-1"]
    assert shirt["unit_price"].iloc[0] == 1000  # discount per unit removed
    assert "Socks" in set(b.sales["sku"])  # no SKU -> name used
    assert b.sales["date"].iloc[0].date() == _days(70)[0]  # IST date kept
    assert b.sales["supplier"].iloc[0] == "Weaver Co"


def test_shopify_products_csv_brings_category_supplier_stock():
    raw = (
        b"Handle,Title,Vendor,Product Category,Type,Option1 Value,Variant SKU,Variant Inventory Qty\n"
        b"tee,Basic Tee,Loom,Apparel,T-Shirts,S,TEE-S,12\n"
        b",,,,,M,TEE-M,7\n"
    )
    b = importers.parse("auto", raw, "products_export.csv")
    assert set(b.products["sku"]) == {"TEE-S", "TEE-M"}
    assert set(b.products["category"]) == {"T-Shirts"} and b.products["supplier"].iloc[0] == "Loom"
    assert set(b.inventory["current_stock"]) == {12, 7}


def test_marketplace_import_background_end_to_end():
    h = _auth("mkt1@x.com")
    rows = ["Order ID,Order Item ID,SKU,Product,Quantity,Order Date,Order Status,Invoice Amount"]
    for i, d in enumerate(_days(70)):
        rows.append(f"OD{i},{i},BAG-1,Tote Bag,2,{d.isoformat()},DELIVERED,900")
    r = c.post("/api/import/flipkart", files={"file": ("o.csv", "\n".join(rows).encode())}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "queued"
    jobs.run_pending()
    j = c.get(f"/api/jobs/{r.json()['id']}", headers=h).json()
    assert j["status"] == "done" and j["result"]["saved"]["sales"] == 70
    assert c.post("/api/import/nonsense", files={"file": ("o.csv", b"x")}, headers=h).status_code == 404


def test_import_failure_is_friendly():
    h = _auth("mkt2@x.com")
    r = c.post("/api/import/shopify?background=false", files={"file": ("x.csv", b"a,b\n1,2\n")}, headers=h)
    assert r.status_code == 422 and "Shopify" in r.json()["detail"]


# ------------------------------------------------------------------ category


def test_category_column_in_plain_uploads():
    h = _auth("cat1@x.com")
    s = io.BytesIO()
    pd.DataFrame(
        {
            "date": [d.isoformat() for d in _days(70)],
            "sku": "A1",
            "quantity": 3,
            "unit_price": 50,
            "name": "Widget",
            "category": "Hardware",
        }
    ).to_csv(s, index=False)
    assert c.post("/api/upload/sales", files={"file": ("s.csv", s.getvalue())}, headers=h).status_code == 200
    prod = c.get("/api/dashboard", headers=h).json()["inventory"][0]
    assert prod["category"] == "Hardware"


def test_worker_thread_and_scheduler_start_stop():
    import time

    uid = services.new_user("thread1@x.com", PW)
    ran = []
    jobs.schedule("test-tick", every=3600)(lambda: ran.append(1))
    jobs.start()
    try:
        jid = jobs.enqueue(uid, "upload", {"upload_kind": "expenses", "filename": "e.csv"}, blob=b"date,amount\n")
        for _ in range(50):
            j = jobs.get(uid, jid)
            if j["status"] in ("done", "failed") and ran:
                break
            time.sleep(0.1)
    finally:
        jobs.stop()
        jobs.SCHEDULES[:] = [s for s in jobs.SCHEDULES if s["name"] != "test-tick"]
    assert j["status"] == "failed" and ran  # the empty file fails cleanly in the worker thread
