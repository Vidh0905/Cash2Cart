import os
import tempfile

# Must run BEFORE `app` is imported anywhere: fresh temp DB per test session, limiter off.
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["RATE_LIMIT"] = "off"
os.environ["ENV"] = "test"
os.environ["EXPOSE_TOKEN"] = "true"  # existing tests use Bearer from body; see test_token_cookie_only.py
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret-123"

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_cache():
    from app import services

    services.reset_all()
    yield
