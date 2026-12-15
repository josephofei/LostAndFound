from flask import Blueprint
from flask import g, render_template

bp = Blueprint("pages", __name__)


@bp.app_context_processor
def inject_user_info():
    user = g.get("user")
    name = user.account.name if user else ""
    parts = name.split()
    initials = (parts[0][0] + parts[-1][0] if len(parts) > 1 else name[:2]).upper()
    return dict(
        user_name=name,
        user_initials=initials,
        user_email=user.account.email if user else "",
    )


@bp.get("/")
def login():
    return render_template("login.html")


@bp.get("/register")
def register():
    return render_template("register.html")


@bp.get("/forgot-password")
def forgot_password():
    return render_template("forgotpassword.html")


@bp.get("/admin-login")
def admin_login_page():
    return render_template("admin_login.html")


@bp.get("/admin-register")
def admin_register_page():
    return render_template("admin_register.html")


@bp.get("/app/", defaults={"asset": "index.html"})
@bp.get("/app/assets/<asset>")
def frontend(asset):
    from flask import current_app, send_from_directory, abort
    from pathlib import Path
    import re

    if asset not in {"index.html", "THIRD-PARTY.txt"} and not re.fullmatch(
        r"[\w.-]+\.(js|css|woff2|svg)", asset
    ):
        abort(404)
    return send_from_directory(
        Path(current_app.root_path) / "frontend" / "dist",
        asset if asset == "index.html" else "assets/" + asset,
    )


@bp.get("/healthz")
def health():
    from models import db

    # Also check that the latest schema is installed.
    ready = (
        db.session.scalar(db.text("SELECT version_num FROM alembic_version")) == "002"
    )
    return {"ready": ready}, 200 if ready else 503
