from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile

from .. import auth, db, ingest, jobs, pipeline, services
from ..ratelimit import Limiter
from ..schemas import DemoOut, JobOut, StatusOut, UploadOut
from ..settings import get_settings

router = APIRouter(prefix="/api", tags=["data"])

RL_UPLOAD = Limiter(20, 60, "upload")
TEMPLATES = {
    "sales": "date,sku,quantity,unit_price,unit_cost\n2025-01-01,SKU001,3,250,170\n2025-01-02,SKU001,5,250,170\n",
    "inventory": "sku,current_stock,lead_time_days\nSKU001,120,7\n",
    "expenses": "date,category,amount\n2025-01-01,rent,60000\n",
    "stock_history": "date,sku,closing_stock\n2025-01-01,SKU001,120\n2025-01-02,SKU001,0\n",
    "products": (
        "sku,name,category,gst_rate,moq,pack_size,supplier,supplier_phone,lead_time_sd\n"
        "SKU001,Basmati Rice 5kg,Grocery,5,12,12,Sharma Traders,9876543210,2\n"
    ),
}
KINDS = ("sales", "inventory", "expenses", "stock_history", "products")


@router.get("/status", response_model=StatusOut)
def status(uid: int = Depends(auth.current_user)):
    return {k: ingest.has(k, uid) for k in KINDS}


@router.get("/template/{kind}")
def template(kind: str):
    if kind not in TEMPLATES:
        raise HTTPException(404, "unknown template")
    return Response(
        TEMPLATES[kind],
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={kind}_template.csv"},
    )


@router.post("/upload/{kind}", response_model=UploadOut | JobOut)
async def upload(
    kind: str,
    file: UploadFile,
    background: bool = False,
    uid: int = Depends(auth.current_user),
    _rl=Depends(RL_UPLOAD),
):
    """Standard upload. `?background=true` queues it and returns a job to poll at /api/jobs/{id}."""
    if kind not in ingest.ALIASES:
        raise HTTPException(400, "Unknown upload type")
    limit = get_settings().max_upload_mb * 1024 * 1024
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"File is too big (max {get_settings().max_upload_mb} MB)")
    if background:
        if jobs.active_count(uid) >= get_settings().jobs_max_active_per_user:
            raise HTTPException(429, "Too many files are still being processed. Please wait a moment.")
        jid = jobs.enqueue(uid, "upload", {"upload_kind": kind, "filename": file.filename or ""}, blob=raw)
        return jobs.get(uid, jid)
    try:
        return pipeline.process_upload(uid, kind, raw, file.filename or "x.csv")
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/demo", response_model=DemoOut)
def demo(uid: int = Depends(auth.current_user)):
    rows = services.load_demo(uid)
    db.audit(uid, "demo", f"{rows} rows")
    return {"ok": True, "rows": rows}
