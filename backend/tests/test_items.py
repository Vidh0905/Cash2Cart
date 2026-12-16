from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)


def _guest():
    r = c.post("/api/guest")
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def _by_sku(h):
    return {i["sku"]: i for i in c.get("/api/items", headers=h).json()["items"]}


def test_items_need_login():
    assert c.get("/api/items").status_code == 401
    assert c.post("/api/items", json={"name": "x"}).status_code == 401


def test_list_has_names_stock_and_price():
    h = _guest()
    items = _by_sku(h)
    assert len(items) == 30
    first = items["SKU001"]
    assert first["name"] == "Basmati Rice 5kg"
    assert first["current_stock"] is not None and first["price"] and first["has_sales"]


def test_add_edit_stock_delete_cycle():
    h = _guest()
    r = c.post("/api/items", headers=h, json={"name": "  Jaggery 1kg ", "category": "Grocery", "current_stock": 12})
    assert r.status_code == 200, r.text
    sku = r.json()["sku"]
    assert sku.startswith("ITM-")
    it = _by_sku(h)[sku]
    assert it["name"] == "Jaggery 1kg" and it["current_stock"] == 12 and not it["has_sales"]

    # second auto code is different
    sku2 = c.post("/api/items", headers=h, json={"name": "Honey"}).json()["sku"]
    assert sku2 != sku

    # duplicate code (case-insensitive) is refused
    assert c.post("/api/items", headers=h, json={"name": "Dup", "sku": sku.lower()}).status_code == 409
    # bad input
    assert c.post("/api/items", headers=h, json={"name": ""}).status_code == 422
    assert c.post("/api/items", headers=h, json={"name": "x", "current_stock": -1}).status_code == 422
    assert c.post("/api/items", headers=h, json={"name": "x", "sku": "a/b"}).status_code == 422

    # edit only what is sent; null clears an optional field
    assert c.patch(f"/api/items/{sku}", headers=h, json={"supplier": "Gupta", "lead_time_days": 4}).status_code == 200
    it = _by_sku(h)[sku]
    assert it["supplier"] == "Gupta" and it["lead_time_days"] == 4 and it["name"] == "Jaggery 1kg"
    c.patch(f"/api/items/{sku}", headers=h, json={"supplier": None})
    assert _by_sku(h)[sku]["supplier"] is None
    assert c.patch(f"/api/items/{sku}", headers=h, json={"name": None}).status_code == 422
    assert c.patch("/api/items/NOPE", headers=h, json={"name": "x"}).status_code == 404

    # stock: add, subtract, set, and never below zero
    assert c.post("/api/items/stock", headers=h, json={"sku": sku, "change": 8}).json()["current_stock"] == 20
    assert c.post("/api/items/stock", headers=h, json={"sku": sku, "change": -5}).json()["current_stock"] == 15
    assert c.post("/api/items/stock", headers=h, json={"sku": sku, "set_to": 40}).json()["current_stock"] == 40
    assert c.post("/api/items/stock", headers=h, json={"sku": sku, "change": -41}).status_code == 422
    assert c.post("/api/items/stock", headers=h, json={"sku": sku}).status_code == 422
    assert c.post("/api/items/stock", headers=h, json={"sku": "NOPE", "change": 1}).status_code == 404
    assert _by_sku(h)[sku]["current_stock"] == 40

    # delete
    assert c.delete(f"/api/items/{sku}", headers=h).json() == {"ok": True, "kept_history": False}
    assert sku not in _by_sku(h)
    assert c.delete(f"/api/items/{sku}", headers=h).status_code == 404


def test_delete_keeps_or_removes_sales_history():
    h = _guest()
    r = c.delete("/api/items/SKU002", headers=h)
    assert r.json()["kept_history"] is True
    it = _by_sku(h)["SKU002"]  # still known through its sales, but no longer named or stocked
    assert it["name"] is None and it["current_stock"] is None and it["has_sales"]
    assert c.delete("/api/items/SKU002?history=true", headers=h).json()["kept_history"] is False
    assert "SKU002" not in _by_sku(h)
    assert c.get("/api/dashboard", headers=h).status_code == 200  # the plan still builds


def test_edit_item_known_only_from_sales_creates_rows():
    h = _guest()
    c.delete("/api/items/SKU003", headers=h)  # leaves sales only
    assert c.patch("/api/items/SKU003", headers=h, json={"name": "Renamed", "current_stock": 9}).status_code == 200
    it = _by_sku(h)["SKU003"]
    assert it["name"] == "Renamed" and it["current_stock"] == 9


def test_changes_flow_into_the_order_plan():
    h = _guest()
    c.post("/api/items/stock", headers=h, json={"sku": "SKU004", "set_to": 0})
    rows = {r["sku"]: r for r in c.get("/api/dashboard", headers=h).json()["inventory"]}
    assert rows["SKU004"]["status"] == "critical"
    c.patch("/api/items/SKU004", headers=h, json={"name": "Atta Special"})
    rows = {r["sku"]: r for r in c.get("/api/dashboard", headers=h).json()["inventory"]}
    assert rows["SKU004"]["name"] == "Atta Special"


def test_users_cannot_touch_each_others_items():
    a, b = _guest(), _guest()
    assert c.post("/api/items", headers=a, json={"name": "Secret", "sku": "MINE-1"}).status_code == 200
    assert "MINE-1" not in _by_sku(b)
    assert c.delete("/api/items/MINE-1", headers=b).status_code == 404
    assert c.post("/api/items/stock", headers=b, json={"sku": "MINE-1", "change": 1}).status_code == 404
    assert "MINE-1" in _by_sku(a)
