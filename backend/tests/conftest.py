"""
Pytest fixtures using an isolated temporary SQLite database per test.

Note: We set JWT_SECRET, FRONTEND_URL, and DATABASE_URL BEFORE importing the FastAPI app
so config.py reads the test settings cleanly.
"""

import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Create a temporary test DB file path before importing app modules
_tmp_db_fd, _tmp_db_path = tempfile.mkstemp(prefix="eatgood_test_", suffix=".db")
os.close(_tmp_db_fd)

os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db_path}"
os.environ["JWT_SECRET"] = "test-secret-key-for-eatgood-pytest-only-123456"
os.environ["FRONTEND_URL"] = "http://testserver"
os.environ["LOGIN_RATE_LIMIT_MAX_ATTEMPTS"] = "5"
os.environ["LOGIN_RATE_LIMIT_WINDOW_SECONDS"] = "60"

from app.config import get_settings  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.rate_limit import login_rate_limiter  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():
    """Start every test with fresh empty tables and cleared login rate limits."""
    get_settings.cache_clear()
    login_rate_limiter.clear_all()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session", autouse=True)
def cleanup_temp_db():
    yield
    engine.dispose()
    if os.path.exists(_tmp_db_path):
        os.remove(_tmp_db_path)
