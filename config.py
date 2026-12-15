"""Environment-specific policy. Test and development never inherit a deployment URL."""

from datetime import timedelta
import os
from pathlib import Path
import secrets
from dotenv import dotenv_values
from sqlalchemy.engine import make_url


def settings(environment, instance, testing_url, upload_folder):
    mode = environment or os.getenv("APP_ENV", "production")
    if mode not in {"production", "local", "test"}:
        raise ValueError("Unknown environment")
    test = mode == "test"
    production = mode == "production"
    path = Path(instance)
    if test:
        env = {
            "SECRET_KEY": secrets.token_hex(32),
            "ADMIN_SETUP_KEY": secrets.token_hex(32),
        }
        url = testing_url or "sqlite://"
        target = make_url(url)
        if target.get_backend_name() == "postgresql":
            # Test-only Unix socket under an owner-private ephemeral cluster.
            host = Path(target.query.get("host", ""))
            if (
                target.host
                or target.database != "portfolio_test"
                or not host.is_absolute()
                or host.parent != Path(__file__).resolve().parent / ".venv"
                or not host.name.startswith("pgtest-")
                or host.is_symlink()
                or not (host / "data" / "postmaster.pid").is_file()
                or set(target.query) != {"host"}
            ):
                raise ValueError("Only an isolated local test cluster is permitted")
        elif url != "sqlite://":
            raise ValueError("Tests use in-memory SQLite")
    elif production:
        env = os.environ
        url = env.get("DATABASE_URL")
        if not url:
            raise RuntimeError("Set DATABASE_URL explicitly")
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        if make_url(url).drivername != "postgresql+psycopg2":
            raise RuntimeError("Production requires PostgreSQL")
    else:
        private = path.parent / ".env"
        if private.is_symlink():
            raise RuntimeError("Expected a local .env")
        env = {**dotenv_values(private, interpolate=False), **os.environ}
        database = path / "modernization.sqlite3"
        if path.is_symlink() or database.is_symlink():
            raise RuntimeError("Invalid database path")
        url = "sqlite:///" + str(database)
    if not test and testing_url:
        raise ValueError("Test overrides require test configuration")
    if Path(make_url(url).database or "").name == "inspection.sqlite3":
        raise RuntimeError("Inspection archive protected")
    key = env.get("SECRET_KEY", "")
    admin = env.get("ADMIN_SETUP_KEY", "")
    if not key or len(key.strip()) < 32:
        raise RuntimeError("Use at least 32 random characters for SECRET_KEY")
    if admin and (len(admin.strip()) < 24 or admin == key):
        raise RuntimeError("Use a separate random administrator key")
    enabled = production and env.get("ENABLE_MAIL") == "1"
    if enabled and not (env.get("MAIL_USERNAME") and env.get("MAIL_PASSWORD")):
        raise RuntimeError("Email requires SMTP configuration")
    return dict(
        TESTING=test,
        REGISTRATION_OPEN=not production,
        DEBUG=False,
        SECRET_KEY=key,
        ADMIN_SETUP_KEY=admin,
        COMMUNITY_NAME=env.get(
            "COMMUNITY_NAME", "Southern Connecticut State University"
        ),
        COMMUNITY_SHORT_NAME=env.get("COMMUNITY_SHORT_NAME")
        or ("SCSU" if not env.get("COMMUNITY_NAME") else "Community"),
        CAMPUS_DOMAIN=env.get("CAMPUS_DOMAIN", "southernct.edu").lower(),
        SESSION_COOKIE_SECURE=production,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        UPLOAD_FOLDER=str(upload_folder or path / "uploads"),
        MAIL_SERVER="smtp.gmail.com",
        MAIL_PORT=587,
        MAIL_USE_TLS=True,
        MAIL_USERNAME=env.get("MAIL_USERNAME") if enabled else None,
        MAIL_PASSWORD=env.get("MAIL_PASSWORD") if enabled else None,
        MAIL_DEFAULT_SENDER=(
            env["MAIL_USERNAME"] if enabled else "offline@example.invalid"
        ),
        MAIL_SUPPRESS_SEND=not enabled,
        SQLALCHEMY_DATABASE_URI=url,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "hide_parameters": True},
    )
