"""Set the database and network boundary before importing application code."""

import re
import os
import secrets
import socket
import tempfile
from pathlib import Path
import pytest

sandbox = tempfile.TemporaryDirectory()
directory = Path(sandbox.name)
os.environ.update(
    DATABASE_URL="sqlite:///" + str(directory / "test.sqlite3"),
    SECRET_KEY=secrets.token_hex(32),
    ADMIN_SETUP_KEY=secrets.token_hex(32),
    MAIL_USERNAME="tests@example.invalid",
    MAIL_PASSWORD="",
    ENABLE_MAIL="0",
    APP_ENV="test",
    PYTHON_DOTENV_DISABLED="1",
    FLASK_DEBUG="0",
)


def offline(*args, **kwargs):
    raise AssertionError("Tests must stay offline")


guard = pytest.MonkeyPatch()
guard.setattr(socket.socket, "connect", offline)
guard.setattr(socket, "getaddrinfo", offline)
import app as site
from models import db


def pytest_unconfigure(config):
    guard.undo()
    sandbox.cleanup()


@pytest.fixture(autouse=True)
def isolated(tmp_path):
    site.app.config.update(
        TESTING=True, UPLOAD_FOLDER=str(tmp_path), MAIL_SUPPRESS_SEND=True
    )
    site.app.extensions["mail"].suppress = True
    with site.app.app_context():
        assert db.engine.name == "sqlite"
        assert Path(db.engine.url.database).resolve().parent == directory.resolve()
        db.create_all()
    yield
    with site.app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client():
    return site.app.test_client()


def post(c, path, **kwargs):
    page = c.get("/")
    token = re.search(rb'name="csrf-token" content="([^"]+)"', page.data)[1].decode()
    return c.post(path, headers={"X-CSRFToken": token}, **kwargs)


@pytest.fixture
def student():
    def create():
        c = site.app.test_client()
        login = dict(
            email=secrets.token_hex(8) + "@southernct.edu",
            password=secrets.token_urlsafe(),
        )
        assert (
            post(c, "/api/register", json=dict(login, name="Demo Student")).status_code
            == 200
        )
        assert post(c, "/api/login", json=login).json["redirect"] == "/dashboard"
        return c, login

    return create


@pytest.fixture
def admin():
    c = site.app.test_client()
    login = dict(username="test-admin", password=secrets.token_urlsafe())
    assert (
        post(
            c,
            "/api/admin-register",
            json=dict(login, setup_key=site.app.config["ADMIN_SETUP_KEY"]),
        ).status_code
        == 200
    )
    assert post(c, "/api/admin-login", json=login).json["success"]
    return c


@pytest.fixture
def fields():
    return dict(
        title="Book",
        category="Books",
        description="Blue",
        location="Buley Library",
        date_found="2025-01-01",
    )


@pytest.fixture
def owner(student, fields):
    c, _ = student()
    assert post(c, "/api/listings", data=fields).json["id"] == 1
    return c
