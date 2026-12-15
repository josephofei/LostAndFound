from datetime import datetime, timedelta
from io import BytesIO
import pytest
from PIL import Image
from sqlalchemy import inspect
from conftest import app
from models import Account, User, Post, Message, Report, Feedback, SecurityState, db
from migrate import initialize
from delivery import mail
from conftest import post


def test_listing_lifecycle(owner, fields):
    assert owner.get("/listing-info?id=1").status_code == 200
    assert owner.get("/edit_listing?edit=1").status_code == 200
    assert owner.get("/my_listings").status_code == 200
    assert owner.get("/api/listings/feed").json["active_ids"] == [1]
    data = dict(fields, item_name="New", date_found="2025-03-02")
    assert post(owner, "/listings/update/1", data=data).status_code == 200
    with app.app_context():
        assert Post.query.one().post_date == datetime(2025, 3, 2)
    assert post(owner, "/delete-listing/1").status_code == 200
    assert owner.get("/listing-info?id=1").status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/api/listings/claim/1",
        "/api/listings/unclaim/1",
        "/delete-listing/1",
        "/api/listings/update/1",
        "/listings/update/1",
        "/api/admin/delete-post/1",
        "/api/admin/toggle-ban/1",
        "/api/admin/toggle-claimed/1",
    ],
)
def test_ownership(owner, student, path):
    c, _ = student()
    assert post(c, path).status_code == 403
    with app.app_context():
        assert Post.query.one().is_claimed is False
        assert not db.session.get(Account, 1).is_banned


def test_claim_cleanup(owner, admin, student):
    c, _ = student()
    assert (
        post(c, "/api/messages/1", json=dict(receiver_id=1, text="Hello")).status_code
        == 200
    )
    assert post(owner, "/api/listings/claim/1").status_code == 200
    with app.app_context():
        assert Post.query.one().claimed_at is not None
    assert post(owner, "/api/listings/unclaim/1").status_code == 200
    with app.app_context():
        assert Post.query.one().claimed_at is None
    assert post(admin, "/api/admin/toggle-claimed/1").status_code == 200
    runner = app.test_cli_runner()
    assert runner.invoke(args=["cleanup"]).exit_code == 0
    with app.app_context():
        assert Post.query.one().claimed_at
        Post.query.one().claimed_at = datetime.utcnow() - timedelta(days=31)
        db.session.commit()
    assert runner.invoke(args=["cleanup"]).exit_code == 0
    with app.app_context():
        assert not Post.query.count() and Message.query.one().post_id is None
    assert (
        post(
            owner, "/api/messages/0", json=dict(receiver_id=2, text="Reply")
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("title", " "),
        ("description", "a" * 1001),
        ("category", "Invalid"),
        ("location", ""),
        ("date_found", "2025-02-30"),
        ("date_found", "2999-01-01"),
    ],
)
def test_invalid_listing(student, fields, field, value):
    c, _ = student()
    fields[field] = value
    assert post(c, "/api/listings", data=fields).status_code == 400


def image():
    f = BytesIO()
    Image.new("RGB", (10, 10)).save(f, "PNG")
    f.seek(0)
    return f


@pytest.mark.parametrize(
    "name", ["../a.png", "a.html", "a.jpg", "filename", "fake.png", "large.png"]
)
def test_upload_rejected(student, fields, name):
    c, _ = student()
    f = image()
    if name == "fake.png":
        f = BytesIO(b"not an image")
    if name == "large.png":
        f = BytesIO(bytes(6 * 1024 * 1024))
    fields["image"] = (f, name)
    assert post(c, "/api/listings", data=fields).status_code == (
        413 if name == "large.png" else 400
    )


def test_photo_and_html(student, fields, tmp_path, client):
    c, _ = student()
    fields.update(image=(image(), "ok.png"), title='<b>"Book"</b>')
    assert post(c, "/api/listings", data=fields).status_code == 200
    assert b"&lt;b&gt;" in c.get("/dashboard").data
    photo = next(tmp_path.iterdir())
    assert photo.suffix == ".jpg" and Image.open(photo).format == "JPEG"
    assert c.get("/images/" + photo.name).status_code == 200
    assert client.get("/images/" + photo.name).status_code == 302
    assert post(c, "/delete-listing/1").status_code == 200 and not photo.exists()


def test_messages_are_private(owner, student):
    sender, _ = student()
    third, _ = student()
    url = "/api/messages/1"
    assert owner.get(url).status_code == 400
    assert post(owner, url, json=dict(receiver_id=3, text="Hello")).status_code == 403
    assert post(sender, url, json=dict(receiver_id=1, text=" ")).status_code == 400
    with mail.record_messages() as outbox:
        assert (
            post(sender, url, json=dict(receiver_id=1, text="Hello")).status_code == 200
        )
    assert len(outbox) == 1
    assert third.get(url + "?other_user_id=2").status_code == 403
    assert third.get(url + "?other_user_id=1").json["items"] == []
    assert third.get("/api/conversations").json["items"] == []
    assert post(third, url, json=dict(receiver_id=2, text="Hello")).status_code == 403
    assert owner.get(url + "?other_user_id=2").json["items"][0]["text"] == "Hello"
    assert post(owner, url, json=dict(receiver_id=2, text="Reply")).status_code == 200
    assert len(sender.get(url + "?other_user_id=1").json["items"]) == 2


def test_reports_feedback_and_account_deletion(owner, student, admin):
    c, _ = student()
    assert (
        post(c, "/api/report", json=dict(post_id=1, reason="unknown")).status_code
        == 400
    )
    assert (
        post(c, "/api/report", json=dict(post_id=1, reason="False Claim")).status_code
        == 200
    )
    for invalid in [0, 6, True, {}, -1]:
        assert post(c, "/api/feedback", json=dict(rating=invalid)).status_code == 400
    assert (
        post(c, "/api/feedback", json=dict(rating="5", comment="Useful")).status_code
        == 200
    )
    assert (
        post(c, "/api/messages/1", json=dict(receiver_id=1, text="Hello")).status_code
        == 200
    )
    assert admin.get("/admin").status_code == 200
    assert (
        post(
            c, "/api/profile/update", json=dict(nickname="Private", user_id=1)
        ).status_code
        == 200
    )
    assert b"Private" not in owner.get("/profile").data
    assert post(c, "/api/profile/delete-account").status_code == 200
    with app.app_context():
        assert not any(m.query.count() for m in (Feedback, Report, Message))
        assert Account.query.count() == User.query.count() == Post.query.count() == 1
        assert not SecurityState.query.filter_by(account_id=2).count()


def test_additive_migration_preserves_rows(owner):
    with app.app_context():
        # Simulate a legacy schema in the disposable database only.
        with db.engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE post DROP COLUMN claimed_at")
        initialize()
        initialize()
        assert Post.query.one().item_name == "Book"
        assert "claimed_at" in {
            c["name"] for c in inspect(db.engine).get_columns("post")
        }


def test_owner_delete_cascades_and_removes_image(student, fields, tmp_path):
    owner, _ = student()
    sender, _ = student()
    assert (
        post(
            owner, "/api/listings", data=dict(fields, image=(image(), "book.png"))
        ).status_code
        == 200
    )
    assert (
        post(
            sender, "/api/messages/1", json=dict(receiver_id=1, text="Hello")
        ).status_code
        == 200
    )
    assert (
        post(
            sender, "/api/report", json=dict(post_id=1, reason="False Claim")
        ).status_code
        == 200
    )
    assert post(owner, "/api/profile/delete-account").status_code == 200
    assert owner.get("/profile").status_code == 302
    assert sender.get("/profile").status_code == 200
    assert not list(tmp_path.iterdir())
    with app.app_context():
        assert Account.query.count() == User.query.count() == 1
        assert not any(m.query.count() for m in (Post, Report, Message))
        assert db.engine.name != "sqlite" or (
            not db.session.connection()
            .exec_driver_sql("PRAGMA foreign_key_check")
            .all()
        )


def test_edit_photo_and_admin_removal(owner, fields, tmp_path, admin):
    data = dict(fields, item_name="Photo", image=(image(), "test.png"))
    assert post(owner, "/api/listings/update/1", data=data).status_code == 200
    assert admin.get("/images/" + next(tmp_path.iterdir()).name).status_code == 200
    assert post(admin, "/api/admin/delete-post/1").status_code == 200
    assert not list(tmp_path.iterdir())


def test_page_contracts(student, client):
    c, _ = student()
    for route in [
        "/",
        "/register",
        "/forgot-password",
        "/admin-login",
        "/admin-register",
    ]:
        response = client.get(route)
        assert response.status_code == 200 and b"csrf-token" in response.data
    for route in [
        "/profile",
        "/my_listings",
        "/dashboard",
        "/messages",
        "/createlisting",
        "/feedback",
    ]:
        assert client.get(route).status_code == 302
        response = c.get(route)
        assert response.status_code == 200 and b"csrf-token" in response.data
    assert c.get("/admin").status_code == 403
    assert c.post("/api/profile/delete-account").status_code == 400
    assert post(client, "/api/profile/delete-account").status_code == 401
    assert client.get("/static/images/untrusted.js").status_code == 404


def test_claim_rejects_anonymous_even_with_csrf(owner, client):
    assert post(client, "/api/listings/claim/1").status_code == 401
    assert post(client, "/api/listings/unclaim/1").status_code == 401
    assert post(client, "/api/admin/delete-post/1").status_code == 401
