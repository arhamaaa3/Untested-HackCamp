import os

os.environ["SCAN_CENTRE_DB"] = "sqlite://"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from security_scan_centre import models  # noqa: F401  (registers the tables)
from security_scan_centre.backend import scanner
from security_scan_centre.config import settings
from security_scan_centre.database import Base, get_db
from security_scan_centre.main import app

VULNERABLE_CODE = 'def find(db, name):\n    return db.execute(f"SELECT * FROM users WHERE name = \'{name}\'")\n'


@pytest.fixture()
def repo_dir(tmp_path):
    repo = tmp_path / "demo"
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "users.py").write_text(VULNERABLE_CODE)
    (repo / "requirements.txt").write_text("")
    return repo


@pytest.fixture()
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture()
def client(tmp_path, repo_dir, session_factory, monkeypatch):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(scanner, "SessionLocal", session_factory)  # background scan job
    monkeypatch.setattr(settings, "REPOS_DIR", tmp_path.resolve())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()