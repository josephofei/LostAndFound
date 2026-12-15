import secrets
import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from conftest import app, post
from app import create_app
from models import db, Post, Claim
from migrate import initialize


def change(c, path, method="PATCH", **data):
    token = c.get("/api/csrf").json["csrf_token"]
    return c.open(
        "/api/" + path, method=method, json=data, headers={"X-CSRFToken": token}
    )


def test_factory(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///inspection.sqlite3")
    monkeypatch.setenv("ENABLE_MAIL", "1")
    monkeypatch.setenv("SECRET_KEY", secrets.token_hex(32))
    monkeypatch.delenv("ADMIN_SETUP_KEY", raising=False)
    local = create_app("local")
    assert local.config["MAIL_SUPPRESS_SEND"] and local.config[
        "SQLALCHEMY_DATABASE_URI"
    ].endswith("modernization.sqlite3")
    isolated = create_app("test")
    assert isolated.secret_key != app.secret_key and isolated.testing
    with pytest.raises(ValueError):
        create_app("test", testing_url="sqlite:///test.db")
    with pytest.raises(ValueError):
        create_app("test", testing_url="postgresql://example.invalid/test")
    with pytest.raises(RuntimeError):
        create_app("production")
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/unused")
    monkeypatch.setenv("ENABLE_MAIL", "0")
    prod = create_app("production")
    assert prod.config["SESSION_COOKIE_SECURE"] and not prod.debug


def test_legacy_upgrade():
    with app.app_context():
        initialize("001")
        with db.engine.begin() as c:
            c.exec_driver_sql(
                "INSERT INTO account(id,name,email,password) VALUES (1,'Demo','demo@example.invalid','disabled')"
            )
            c.exec_driver_sql(
                """INSERT INTO "user"(id,username,account_id) VALUES(1,'Demo',1)"""
            )
            c.exec_driver_sql(
                "INSERT INTO post(id,user_id,item_name) VALUES(1,1,'Bag')"
            )
        initialize()
        initialize()
        assert Post.query.one().listing_type is None
        assert set(inspect(db.engine).get_table_names()) == set(db.metadata.tables) | {
            "alembic_version"
        }
        with pytest.raises(IntegrityError):
            Post.query.one().listing_type = "other"
            db.session.commit()
        db.session.rollback()


def test_errors(client, owner, student):
    for url, status in [("listings", 401), ("missing", 404)]:
        r = client.get("/api/" + url)
        assert (
            r.status_code == r.json["status"] == status and r.json["success"] is False
        )
    other, _ = student()
    assert owner.patch("/api/listings/1", json={}).status_code == 400
    assert change(other, "listings/1", title="Other").status_code == 403
    assert change(other, "listings/1", "DELETE").status_code == 403
    assert (
        change(owner, "listings/1", color="green").json["listing"]["color"] == "green"
    )
    assert change(owner, "listings/1", "DELETE").json["success"]


def test_search(owner, fields):
    url = "/api/listings"
    data = dict(
        fields,
        title="Atlas",
        listing_type="lost",
        date_found="2025-02-01",
        description="Map 50%",
        color="Navy",
    )
    assert post(owner, url, json=data).json["id"] == 2
    for invalid in [
        dict(listing_type=""),
        dict(listing_type="unspecified"),
        dict(description="bad\x01"),
        dict(color="a" * 41),
        dict(status="claimed"),
    ]:
        assert post(owner, url, json={**fields, **invalid}).status_code == 400
    result = owner.get(
        url,
        query_string=dict(
            q="50%",
            listing_type="lost",
            category="Books",
            status="active",
            location="Buley Library",
            color="navy",
        ),
    ).json
    assert result["total"] == 1 and result["items"][0]["id"] == 2
    for sort, ids in [("oldest", [1, 2]), ("title", [2, 1]), ("newest", [2, 1])]:
        for page, item in enumerate(ids, 1):
            r = owner.get(url, query_string=dict(sort=sort, page=page, per_page=1)).json
            assert r["pages"] == 2 and r["items"][0]["id"] == item
    for bad in ["page=0", "per_page=51", "sort=bad", "status=bad", "listing_type=bad"]:
        assert owner.get(url + "?" + bad).status_code == 400


def test_claim_flow(owner, student, admin):
    first, _ = student()
    second, _ = student()
    path = "/api/listings/1/claims"
    assert post(owner, path).status_code == 403
    assert post(first, path).status_code == 201
    assert post(first, path).status_code == 409
    assert second.get("/api/claims").json["total"] == 0
    assert post(second, path).status_code == 201
    assert owner.get("/api/claims").json["total"] == 2
    for c in [first, second, admin]:
        assert change(c, "claims/1", state="approved").status_code == 403
    assert (
        change(owner, "claims/1", state="approved").json["claim"]["state"] == "approved"
    )
    assert change(owner, "claims/2", state="approved").status_code == 409
    assert second.get("/api/claims").json["items"][0]["state"] == "closed"
    assert first.get("/api/listings/1").json["listing"]["status"] == "claimed"
    assert post(second, path).status_code == 409
    assert change(admin, "admin/listings/1", status="active").json["success"]
    assert post(second, path).status_code == 201
    assert (
        change(owner, "claims/3", state="rejected").json["claim"]["state"] == "rejected"
    )
    assert change(admin, "admin/listings/1", "DELETE").json["success"]
    with app.app_context():
        assert Claim.query.count() == 0


def test_moderation(owner, student, admin):
    c, _ = student()
    assert c.get("/api/admin/stats").status_code == 403
    assert admin.get("/api/admin/users").json["total"] == 2
    assert admin.get("/api/admin/listings").json["total"] == 1
    assert post(c, "/api/listings/1/claims").status_code == 201
    assert change(admin, "admin/users/2", is_banned=True).json["is_banned"]
    assert change(owner, "claims/1", state="approved").status_code == 409
    assert c.get("/api/profile").status_code == 401
    stats = admin.get("/api/admin/stats").json
    assert (
        stats["total_users"] == 2 and stats["banned_users"] == stats["total_posts"] == 1
    )
    assert change(owner, "profile", nickname="Demo").json["nickname"] == "Demo"
    assert owner.get("/api/profile").json["nickname"] == "Demo"
    assert post(owner, "/api/logout").json["success"]
    assert owner.get("/api/profile").status_code == 401


def test_concurrent_approval(owner, student):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from services.claims import decide
    from werkzeug.exceptions import Conflict

    with app.app_context():
        if db.engine.name != "postgresql":
            pytest.skip("Requires separate PostgreSQL connections")
    for _ in range(2):
        client, _login = student()
        assert post(client, "/api/listings/1/claims").status_code == 201
    barrier = Barrier(2)

    def approve(i):
        with app.app_context():
            db.session.connection()
            barrier.wait(timeout=5)
            try:
                decide(i, 1, "approved")
                return 200
            except Conflict:
                db.session.rollback()
                return 409

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(approve, [1, 2])) == [200, 409]
    with app.app_context():
        assert Post.query.one().is_claimed
        assert sorted(c.state for c in Claim.query.all()) == ["approved", "closed"]
        Claim.query.filter_by(state="closed").one().state = "approved"
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_frontend_support(admin, owner, student):
    c, _ = student()
    assert c.get("/api/listings?mine=1").json["total"] == 0
    assert owner.get("/api/listings?mine=1").json["total"] == 1
    post(c, "/api/listings/1/claims")
    assert (
        owner.get("/api/claims?direction=incoming").json["items"][0]["title"] == "Book"
    )
    assert c.get("/api/claims?direction=incoming").json["total"] == 0
    assert c.get("/api/claims?direction=outgoing").json["total"] == 1
    post(c, "/api/report", json=dict(post_id=1, reason="False Claim"))
    post(c, "/api/feedback", json=dict(rating=4))
    for page in ("reports", "feedback"):
        assert c.get("/api/admin/" + page).status_code == 403
        assert admin.get("/api/admin/" + page).json["total"] == 1
    assert admin.get("/api/admin/stats").json["username"] == "test-admin"
    assert admin.get("/api/admin/users?q=absent").json["total"] == 0


def test_change_password(student, client):
    user, login = student()
    assert post(client, "/api/login", json=login).status_code == 200
    new = secrets.token_urlsafe()
    payload = dict(
        current_password=login["password"], new_password=new, confirmation=new
    )
    path = "/api/profile/password"
    assert user.post(path, json=payload).status_code == 400
    for changes, status in [
        ({"confirmation": None}, 400),
        ({"current_password": secrets.token_urlsafe()}, 403),
        ({"new_password": new[:8], "confirmation": new[:8]}, 400),
    ]:
        assert post(user, path, json={**payload, **changes}).status_code == status
    assert post(user, path, json=payload).status_code == 200
    for browser in [user, client]:
        assert browser.get("/api/profile").status_code == 401
    assert post(user, "/api/login", json=login).status_code == 401
    assert post(user, "/api/login", json=dict(login, password=new)).status_code == 200
    assert user.get("/api/profile").json["member_since"]
    assert (
        change(user, "profile", nickname=" Sky ", pronouns="they/them").status_code
        == 200
    )
    assert user.get("/api/profile").json["pronouns"] == "they/them"


def test_change_limit(student):
    c, _ = student()
    for _ in range(5):
        assert post(c, "/api/profile/password", json={}).status_code == 400
    assert post(c, "/api/profile/password", json={}).status_code == 429


def test_release_guards(client, monkeypatch):
    assert client.get("/healthz").json["ready"]
    assert post(client, "/api/profile/password", json={}).status_code == 401
    monkeypatch.setitem(app.config, "REGISTRATION_OPEN", False)
    for path in ("register", "admin-register"):
        assert client.get("/" + path).status_code == 403
        assert post(client, "/api/" + path, json={}).status_code == 403
    assert client.get("/profile").status_code == 302
    assert client.get("/api/profile").status_code == 401
