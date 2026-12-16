from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile

from .. import auth, combined, importers, jobs
from ..ratelimit import Limiter
from ..schemas import ImportSource, JobOut
from ..settings import get_settings

router = APIRouter(prefix="/api", tags=["import"])

RL_IMPORT = Limiter(10, 60, "import")


@router.get("/import/sources", response_model=list[ImportSource])
def sources():
    return [{"key": k, "label": v} for k, v in importers.SOURCES.items()]


@router.post("/import/{source}", response_model=JobOut)
async def import_file(
    source: str,
    file: UploadFile,
    background: bool = True,
    uid: int = Depends(auth.current_user),
    _rl=Depends(RL_IMPORT),
):
    """Import a Tally / Flipkart / Amazon / Shopify export.

    By default the file is processed in the background: poll GET /api/jobs/{id}.
    With `?background=false` it is processed before the response (small files).
    """
    if source not in importers.SOURCES:
        raise HTTPException(404, "Unknown import source")
    s = get_settings()
    limit = s.max_import_mb * 1024 * 1024
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"File is too big (max {s.max_import_mb} MB)")
    if jobs.active_count(uid) >= s.jobs_max_active_per_user:
        raise HTTPException(429, "Too many files are still being processed. Please wait a moment.")
    jid = jobs.enqueue(uid, f"import:{source}", {"filename": file.filename or ""}, blob=raw)
    if not background:
        jobs.run_one(jid)
        job = jobs.get(uid, jid)
        if job["status"] == "failed":
            raise HTTPException(422, job["error"])
        return job
    return jobs.get(uid, jid)


@router.post("/upload-combined", response_model=JobOut)
async def upload_combined(
    file: UploadFile,
    background: bool = True,
    uid: int = Depends(auth.current_user),
    _rl=Depends(RL_IMPORT),
):
    """One file with sales + expenses + stock together. Poll GET /api/jobs/{id} (or ?background=false)."""
    s = get_settings()
    limit = s.max_import_mb * 1024 * 1024
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"File is too big (max {s.max_import_mb} MB)")
    if jobs.active_count(uid) >= s.jobs_max_active_per_user:
        raise HTTPException(429, "Too many files are still being processed. Please wait a moment.")
    jid = jobs.enqueue(uid, "combined", {"filename": file.filename or ""}, blob=raw)
    if not background:
        jobs.run_one(jid)
        job = jobs.get(uid, jid)
        if job["status"] == "failed":
            raise HTTPException(422, job["error"])
        return job
    return jobs.get(uid, jid)


@router.get("/template-combined")
def template_combined():
    return Response(
        combined.TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=combined_template.csv"},
    )


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(uid: int = Depends(auth.current_user)):
    return jobs.recent(uid)


@router.get("/jobs/{job_id}", response_model=JobOut)
def job_status(job_id: int, uid: int = Depends(auth.current_user)):
    job = jobs.get(uid, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job
