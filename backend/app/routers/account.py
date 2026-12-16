"""Your data, your rights (India's DPDP Act): download everything we hold, and see what changed when."""

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from .. import auth, db, ingest

router = APIRouter(prefix="/api/account", tags=["account"])

EXPORT_KINDS = ("sales", "inventory", "expenses", "stock_history", "products")


@router.get("/export")
def export_data(uid: int = Depends(auth.current_user)):
    """Everything stored for this account as one JSON download."""
    with db.engine.connect() as c:
        email = c.execute(select(db.User.email).where(db.User.id == uid)).scalar_one_or_none()
    payload = {"exported_at": datetime.now(UTC).isoformat(), "email": email}
    for k in EXPORT_KINDS:
        df = ingest.load(k, uid)
        if df is None:
            payload[k] = []
            continue
        for col in df.columns:
            if str(df[col].dtype).startswith("datetime"):
                df[col] = df[col].dt.strftime("%Y-%m-%d")
        payload[k] = json.loads(df.to_json(orient="records"))
    db.audit(uid, "export", "full data export")
    return Response(
        json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=cash2cart_export.json"},
    )


@router.get("/audit")
def audit_log(uid: int = Depends(auth.current_user)):
    """The last 100 uploads and setting changes on this account."""
    t = db.TABLES["audit_log"]
    with db.engine.connect() as c:
        rows = c.execute(
            select(t.c.at, t.c.action, t.c.detail).where(t.c.user_id == uid).order_by(t.c.id.desc()).limit(100)
        ).all()
    return {"events": [{"at": str(r.at), "action": r.action, "detail": r.detail} for r in rows]}
