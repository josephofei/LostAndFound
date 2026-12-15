"""Set the database and network boundary before importing application code."""

import re
import secrets
import socket
import pytest


def offline(*args, **kwargs):
    raise AssertionError("Tests must stay offline")


guard = pytest.MonkeyPatch()
guard.setattr(socket.socket, "connect", offline)
guard.setattr(socket, "getaddrinfo", offline)
from app import create_app

import os
from sqlalchemy.engine import URL

cluster = os.getenv("PORTFOLIO_TEST_SOCKET")
url = (
    URL.create(
        "postgresql+psycopg2",
        username="postgres",
        database="portfolio_test",
        query={"host": cluster},
    ).render_as_string()
    if cluster
    else None
)
app = create_app("test", testing_url=url)
from models import db
from migrate import initialize


def pytest_unconfigure(config):
    guard.undo()


@pytest.fixture(autouse=True)
def isolated(tmp_path, request):
    app.config.update(
        TESTING=True, UPLOAD_FOLDER=str(tmp_path), MAIL_SUPPRESS_SEND=True
    )
    app.extensions["mail"].suppress = True
    with app.app_context():
        if cluster:
            assert (
                db.engine.name == "postgresql"
                and db.engine.url.query["host"] == cluster
            )
        assert app.testing and db.engine.url.database in (
            None,
            ":memory:",
            "portfolio_test",
        )
        if request.node.name == "test_additive_migration_preserves_rows":
            db.create_all()
        elif request.node.name != "test_legacy_upgrade":
            initialize()
    yield
    with app.app_context():
        db.session.remove()
        db.drop_all()
        with db.engine.begin() as conn:
            conn.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")


@pytest.fixture
def client():
    return app.test_client()


def post(c, path, **kwargs):
    page = c.get("/")
    token = re.search(rb'name="csrf-token" content="([^"]+)"', page.data)[1].decode()
    return c.post(path, headers={"X-CSRFToken": token}, **kwargs)


@pytest.fixture
def student():
    def create():
        c = app.test_client()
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
    c = app.test_client()
    login = dict(username="test-admin", password=secrets.token_urlsafe())
    assert (
        post(
            c,
            "/api/admin-register",
            json=dict(login, setup_key=app.config["ADMIN_SETUP_KEY"]),
        ).status_code
        == 200
    )
    assert post(c, "/api/admin-login", json=login).json["success"]
    return c


@pytest.fixture
def fields():
    return dict(
        title="Book",
        listing_type="found",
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
