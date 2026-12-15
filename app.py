"""Flask composition root. No database or email operations at import time."""

from flask import Flask
from sqlalchemy import event

from config import settings
from delivery import mail
from models import db
from security import auth, protect
from routes import claims, admin, listings, community, messages, accounts, pages
from responses import configure
from services.listings import cleanup


def create_app(environment=None, *, testing_url=None, upload_folder=None):
    app = Flask(__name__)
    app.config.update(
        settings(environment, app.instance_path, testing_url, upload_folder)
    )
    db.init_app(app)
    with app.app_context():
        if db.engine.name == "sqlite":

            @event.listens_for(db.engine, "connect")
            def sqlite_integrity(connection, _record):
                connection.execute("PRAGMA foreign_keys=ON")

    mail.init_app(app)
    configure(app)
    protect(app)
    for group in (
        auth,
        claims.bp,
        accounts.bp,
        listings.bp,
        messages.bp,
        community.bp,
        admin.bp,
        pages.bp,
    ):
        app.register_blueprint(group)
    app.cli.command("cleanup")(cleanup)
    return app
