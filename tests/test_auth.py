import secrets
from datetime import datetime, timedelta
import pytest
from werkzeug.security import check_password_hash
from conftest import app
from delivery import mail
from models import Account, Admin, SecurityState, db
from conftest import post


def test_registration_hash_and_duplicate(client, student):
    _, login = student()
    with app.app_context():
        a = Account.query.one()
        assert a.password != login["password"] and check_password_hash(
            a.password, login["password"]
        )
        hashed = a.password
    form = dict(login, name="Demo")
    duplicate = post(client, "/api/register", json=form)
    assert (
        duplicate.json
        == post(
            client, "/api/register", json=dict(form, email="new@southernct.edu")
        ).json
    )
    assert (
        post(client, "/api/login", json=dict(login, password=hashed)).status_code == 401
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("email", "bad@example.invalid"),
        ("email", "@southernct.edu"),
        ("password", "short"),
        ("name", "  "),
        ("name", "a" * 121),
        ("password", {}),
        ("name", 3),
    ],
)
def test_bad_registration(client, field, value):
    data = dict(
        email="demo@southernct.edu", password=secrets.token_urlsafe(), name="Demo"
    )
    data[field] = value
    assert post(client, "/api/register", json=data).status_code == 400


def test_bad_admin_key_and_admin_auth(client, admin):
    assert (
        post(
            client,
            "/api/admin-register",
            json=dict(
                username="other", setup_key="wrong", password=secrets.token_urlsafe()
            ),
        ).status_code
        == 403
    )
    with app.app_context():
        a = Admin.query.one()
        assert a.admin_password.startswith("scrypt:")
        assert (
            post(
                client,
                "/api/admin-login",
                json=dict(username=a.admin_username, password=a.admin_password),
            ).status_code
            == 401
        )
    assert admin.get("/admin").status_code == 200
    assert post(admin, "/admin-logout").status_code == 303
    assert admin.get("/admin").status_code == 302


def test_logout_revokes_cookie(student):
    c, _ = student()
    assert c.get("/profile").status_code == 200
    token = c.get_cookie("session").value
    assert post(c, "/logout").status_code == 303
    c.set_cookie("session", token)
    assert c.get("/api/conversations").status_code == 401


def test_ban_and_unban(student, admin, client):
    c, identity = student()
    assert post(admin, "/api/admin/toggle-ban/1").status_code == 200
    denied = post(client, "/api/login", json=identity)
    missing = post(
        client, "/api/login", json=dict(identity, email="other@southernct.edu")
    )
    assert (
        denied.status_code == missing.status_code == 401 and denied.json == missing.json
    )
    assert post(admin, "/api/admin/toggle-ban/1").status_code == 200
    assert c.get("/api/conversations").status_code == 401
    assert post(c, "/api/login", json=identity).status_code == 200


def issue(c, email):
    with mail.record_messages() as outbox:
        result = post(c, "/api/forgot-password", json={"email": email})
    assert (
        result.json
        == post(
            c, "/api/forgot-password", json={"email": "unknown@southernct.edu"}
        ).json
    )
    assert len(outbox) == 1
    return dict(email=email, code=outbox[0].body.split()[-1])


def test_recovery_single_use_bound_and_revokes_sessions(student, client):
    c, identity = student()
    updated = dict(identity, password=secrets.token_urlsafe())
    reset = "/api/reset-password"
    verify = "/api/verify-reset-code"
    assert post(client, reset, json=updated).status_code == 400
    code = issue(client, identity["email"])
    assert post(client, reset, json=updated).status_code == 400
    assert post(client, verify, json=dict(code, code="wrong")).status_code == 400
    assert post(client, verify, json=code).status_code == 200
    assert post(c, verify, json=code).status_code == 400
    assert post(c, reset, json=updated).status_code == 400
    assert (
        post(client, reset, json=dict(updated, email="else@southernct.edu")).status_code
        == 400
    )
    cookie = client.get_cookie("session").value
    assert post(client, reset, json=updated).status_code == 200
    client.set_cookie("session", cookie)
    assert post(client, reset, json=identity).status_code == 400
    assert c.get("/api/conversations").status_code == 401
    assert post(c, "/api/login", json=identity).status_code == 401
    assert post(c, "/api/login", json=updated).status_code == 200


@pytest.mark.parametrize("phase", ["code", "grant"])
def test_recovery_expiry(student, client, phase):
    _, identity = student()
    code = issue(client, identity["email"])
    path = "/api/verify-reset-code"
    if phase == "grant":
        assert post(client, path, json=code).status_code == 200
        path = "/api/reset-password"
    with app.app_context():
        SecurityState.query.filter_by(kind=phase).one().expires = (
            datetime.utcnow() - timedelta(seconds=1)
        )
        db.session.commit()
    assert (
        post(client, path, json=dict(identity, **{"code": code["code"]})).status_code
        == 400
    )


def test_throttled(client, monkeypatch):
    monkeypatch.setattr("security.time.time", lambda: 1800000000)
    for i in range(5):
        result = post(
            client, "/api/forgot-password", json=dict(email="demo@southernct.edu")
        )
        assert result.status_code == (200 if i < 4 else 429)


def test_cookie_flags(client):
    cookie = client.get("/").headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie
    assert app.config["MAIL_SUPPRESS_SEND"] and app.extensions["mail"].suppress


def test_recovery_new_request_replaces_previous_code(student, client, monkeypatch):
    _, identity = student()
    sequence = iter((100001, 100002, 100003, 100004))
    monkeypatch.setattr("security.secrets.randbelow", lambda _: next(sequence))
    first = issue(client, identity["email"])
    second = issue(client, identity["email"])
    assert post(client, "/api/verify-reset-code", json=first).status_code == 400
    assert post(client, "/api/verify-reset-code", json=second).status_code == 200
    saved = client.get_cookie("session").value
    assert post(client, "/logout").status_code == 303
    client.set_cookie("session", saved)
    assert post(client, "/api/reset-password", json=identity).status_code == 400


def test_plaintext_fallback_removed_and_session_expiry(student, client):
    c, identity = student()
    with app.app_context():
        Account.query.one().password = identity["password"]
        SecurityState.query.filter_by(kind="login").one().expires = (
            datetime.utcnow() - timedelta(minutes=1)
        )
        db.session.commit()
    assert post(client, "/api/login", json=identity).status_code == 401
    assert c.get("/api/conversations").status_code == 401


def test_disabled_admin_registration(client, monkeypatch):
    monkeypatch.setitem(app.config, "ADMIN_SETUP_KEY", "")
    assert (
        post(
            client,
            "/api/admin-register",
            json=dict(
                username="admin", setup_key="invalid", password=secrets.token_urlsafe()
            ),
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "path,key,limit",
    [
        ("/api/login", "email", 10),
        ("/api/admin-login", "username", 8),
        ("/api/verify-reset-code", "email", 8),
    ],
)
def test_login_recovery_throttles(client, monkeypatch, path, key, limit):
    monkeypatch.setattr("security.time.time", lambda: 1800000000)
    data = {
        key: "demo@southernct.edu",
        "password": secrets.token_urlsafe(),
        "code": "000000",
    }
    for _ in range(limit):
        assert post(client, path, json=data).status_code in (400, 401)
    assert post(client, path, json=data).status_code == 429


def test_switching_recovery_email_revokes_old_grant(student, client):
    _, identity = student()
    code = issue(client, identity["email"])
    assert post(client, "/api/verify-reset-code", json=code).status_code == 200
    old = client.get_cookie("session").value
    post(client, "/api/forgot-password", json={"email": "other@southernct.edu"})
    client.set_cookie("session", old)
    assert post(client, "/api/reset-password", json=identity).status_code == 400
