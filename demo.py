"""Ephemeral, single-process synthetic demonstration. Never opens an existing database."""

import getpass
import os
import secrets
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from werkzeug.security import generate_password_hash
from app import create_app
from dev import offline
from migrate import initialize
from models import Account, Admin, Post, User, db


def build_demo(folder, student_password, admin_password):
    app = create_app("test", upload_folder=folder)
    app.config.update(
        CAMPUS_DOMAIN="example.invalid",
        TESTING=False,
        REGISTRATION_OPEN=False,
        SESSION_COOKIE_NAME="laf_demo",
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    with app.app_context():
        assert db.engine.name == "sqlite" and not db.engine.url.database
        initialize()
        people = []
        for name in ["River Ellis", "Robin Lane", "Sam Reed"]:
            account = Account(
                name=name,
                email=name.split()[0].lower() + "@example.invalid",
                password=generate_password_hash(
                    student_password if not people else secrets.token_urlsafe()
                ),
            )
            people.append(User(account=account, username=name))
        db.session.add(
            Admin(
                admin_username="moderator",
                admin_password=generate_password_hash(admin_password),
            )
        )
        for i, (title, kind, category, color, place, description) in enumerate(
            [
                (
                    "Canvas tote",
                    "lost",
                    "Accessories",
                    "Green",
                    "Buley Library",
                    "Left near the second floor study tables. Has a stitched side pocket.",
                ),
                (
                    "Wireless headphones",
                    "found",
                    "Electronics",
                    "Black",
                    "Student Center",
                    "Found by the cafe. Describe the case to arrange collection.",
                ),
                (
                    "Sketchbook",
                    "found",
                    "Books",
                    "Blue",
                    "Engleman Hall",
                    "Spiral bound with a small sticker on the front.",
                ),
                (
                    "Rain jacket",
                    "lost",
                    "Apparel",
                    "Yellow",
                    "Outside / Grounds",
                    "Last seen near a bench by the quad.",
                ),
                (
                    "Travel mug",
                    "found",
                    "Other",
                    "Silver",
                    "Morrill Hall",
                    "Insulated cup left in the lecture hall.",
                ),
                (
                    "Reading glasses",
                    "lost",
                    "Accessories",
                    "Brown",
                    "Jennings Hall",
                    "Round frames in a soft cloth case.",
                ),
            ]
        ):
            db.session.add(
                Post(
                    author=people[i % 3],
                    item_name=title,
                    listing_type=kind,
                    category=category,
                    color=color,
                    location=place,
                    description=description,
                    post_date=datetime.utcnow() - timedelta(days=i),
                )
            )
        db.session.commit()
    return app


if __name__ == "__main__":
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal.")
    os.umask(0o077)
    sys.addaudithook(offline)
    student = getpass.getpass("Choose a disposable student password: ")
    admin = getpass.getpass("Choose a different disposable administrator password: ")
    if student == admin or not all(
        12 <= len(v.strip()) <= 256 and len(v) <= 256 for v in (student, admin)
    ):
        raise SystemExit("Use distinct passwords of 12–256 characters.")
    with tempfile.TemporaryDirectory(
        dir=Path(__file__).resolve().parent / ".venv"
    ) as folder:
        app = build_demo(folder, student, admin)
        del student, admin
        print("http://127.0.0.1:5056/app/ — river@example.invalid or moderator")
        app.run(
            host="127.0.0.1",
            port=5056,
            debug=False,
            use_reloader=False,
            threaded=False,
            load_dotenv=False,
        )
