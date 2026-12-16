"""Job handlers and scheduled tasks. Importing this module registers them (main.py does that)."""

import logging

from . import db, jobs, pipeline

log = logging.getLogger("cash2cart")


@jobs.handler("upload")
def _upload(uid, payload, blob, progress):
    return pipeline.process_upload(uid, payload["upload_kind"], blob or b"", payload.get("filename", ""), progress)


@jobs.handler("import")
def _import(uid, payload, blob, progress):
    # kind is "import:<source>"
    source = payload["kind"].split(":", 1)[1] if ":" in payload["kind"] else "auto"
    return pipeline.process_import(uid, source, blob or b"", payload.get("filename", ""), progress)


@jobs.handler("combined")
def _combined(uid, payload, blob, progress):
    return pipeline.process_combined(uid, blob or b"", payload.get("filename", ""), progress)


@jobs.schedule("guest-cleanup", every=3600)
def _guest_cleanup():
    n = db.cleanup_guests(24)
    if n:
        log.info("guest cleanup removed %d users", n)


@jobs.schedule("jobs-cleanup", every=6 * 3600)
def _jobs_cleanup():
    n = jobs.cleanup(7)
    if n:
        log.info("removed %d old jobs", n)
