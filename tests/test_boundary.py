import secrets
from conftest import app
from models import db, Account, User, Post
from werkzeug.security import generate_password_hash


def test_csrf_required(client):
    assert client.post("/api/login", json={}).status_code == 400


def test_private_feed(client):
    assert client.get("/api/listings/feed").status_code == 401


def test_claim_requires_login(client):
    with app.app_context():
        a = Account(
            name="Tester",
            email="tester@example.invalid",
            password=generate_password_hash(secrets.token_urlsafe()),
        )
        user = User(account=a, username=a.name)
        db.session.add(Post(author=user, item_name="Book"))
        db.session.commit()
    assert client.post("/api/listings/claim/1").status_code in (400, 401)
