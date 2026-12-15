"""Database-backed login sessions, throttling and single-use recovery."""

import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta

from flask import Blueprint, abort, current_app, g, jsonify, redirect, request, session
from flask_mail import Message as Email
from flask_wtf.csrf import CSRFProtect, generate_csrf
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from models import Account, Admin, User, SecurityState as State, db
from validation import body, text
from delivery import deliver

auth = Blueprint("auth", __name__)
DUMMY = generate_password_hash(secrets.token_urlsafe())
LIMITS = {
    "change_password": 5,
    "login": 10,
    "admin_login": 8,
    "register": 6,
    "admin_register": 5,
    "forgot": 4,
    "verify": 8,
    "reset": 8,
}


def digest(value):
    return hmac.new(
        current_app.secret_key.encode(), value.encode(), hashlib.sha256
    ).hexdigest()


def throttle(action, subject):
    # Shared fixed windows, updated atomically across workers. Never store raw IPs.
    limit = LIMITS[action]
    window = int(time.time()) // 600
    insert = sqlite_insert if db.engine.name == "sqlite" else pg_insert
    for scope, identifier, maximum in (
        ("ip", request.remote_addr or "", limit * 3),
        ("subject", subject, limit),
    ):
        key = digest(f"{action}:{scope}:{window}:{identifier}")
        stmt = insert(State).values(
            key=key,
            kind="rate",
            attempts=1,
            expires=datetime.utcnow() + timedelta(minutes=11),
        )
        count = db.session.scalar(
            stmt.on_conflict_do_update(
                index_elements=[State.key], set_={"attempts": State.attempts + 1}
            ).returning(State.attempts)
        )
        if count > maximum:
            db.session.commit()
            abort(429)
    db.session.commit()


def current_state():
    token = session.get("sid")
    if not token:
        return None
    return db.session.scalar(
        db.select(State)
        .filter_by(key=digest(token), kind="login")
        .where(State.expires > datetime.utcnow())
    )


def load_identity():
    state = current_state()
    if not state:
        return False
    if state.admin_id:
        admin = db.session.get(Admin, state.admin_id)
        if not admin or (state.account_id and not admin.user_id):
            return False
        if admin.user_id:
            linked = db.session.get(User, admin.user_id)
            if (
                not linked
                or linked.account.is_banned
                or (state.account_id and linked.account_id != state.account_id)
            ):
                return False
        g.admin = admin
    if state.account_id:
        account = db.session.get(Account, state.account_id)
        if not account or account.is_banned or not account.user_profile:
            return False
        g.user = account.user_profile
    return True


def protect(app):
    CSRFProtect(app)

    @app.before_request
    def authorize():
        if not current_app.config["REGISTRATION_OPEN"] and request.endpoint in {
            "pages.register",
            "pages.admin_register_page",
            "auth.register",
            "auth.admin_register",
        }:
            abort(403, "Registration is closed on this server.")
        if request.endpoint is None:
            return
        if request.endpoint == "static":
            # Only public code/styles. Uploaded images are served by a separate route.
            name = request.view_args["filename"]
            if "/" in name or "\\" in name or not name.endswith((".js", ".css")):
                abort(404)
            return
        if request.endpoint in {
            "pages.frontend",
            "pages.health",
            "pages.login",
            "pages.register",
            "pages.forgot_password",
            "pages.admin_login_page",
            "pages.admin_register_page",
        } or request.endpoint in {
            "auth.csrf",
            "auth.register",
            "auth.login",
            "auth.logout",
            "auth.admin_register",
            "auth.admin_login",
            "auth.forgot",
            "auth.verify",
            "auth.reset",
        }:
            return
        if any(
            isinstance(v, int) and v > 2147483647 for v in request.view_args.values()
        ):
            abort(404)
        if not load_identity():
            session.clear()
            if request.method == "GET" and not request.path.startswith("/api/"):
                return redirect(
                    "/admin-login"
                    if request.endpoint == "admin.admin_dashboard"
                    else "/"
                )
            abort(401)
        if request.blueprint == "admin":
            if not g.get("admin"):
                abort(403)
        elif request.endpoint == "listings.photo" and g.get("admin"):
            return
        elif not g.get("user"):
            abort(403)


def revoke(account_id):
    linked = (
        db.select(Admin.id)
        .join(User, User.id == Admin.user_id)
        .where(User.account_id == account_id)
    )
    db.session.execute(
        db.delete(State).where(
            (State.account_id == account_id) | (State.admin_id.in_(linked))
        )
    )


def clear_login():
    state = current_state()
    if state:
        db.session.delete(state)
    grant = session.get("recovery")
    if grant:
        db.session.execute(
            db.delete(State).where(State.kind == "grant", State.key == digest(grant))
        )
    session.clear()


def sign_in(account=None, admin=None):
    clear_login()
    sid = secrets.token_urlsafe(32)
    db.session.add(
        State(
            key=digest(sid),
            kind="login",
            account_id=account.id if account else None,
            admin_id=admin.id if admin else None,
            expires=datetime.utcnow() + current_app.permanent_session_lifetime,
        )
    )
    db.session.commit()
    session.update(sid=sid)
    session.permanent = True
    return jsonify(success=True, redirect="/admin" if admin else "/dashboard")


@auth.get("/api/csrf")
def csrf():
    return jsonify(
        csrf_token=generate_csrf(),
        registration_open=current_app.config["REGISTRATION_OPEN"],
        short_name=current_app.config["COMMUNITY_SHORT_NAME"],
        community=current_app.config["COMMUNITY_NAME"],
        domain=current_app.config["CAMPUS_DOMAIN"],
    )


@auth.post("/api/logout")
@auth.post("/logout")
@auth.post("/admin-logout")
def logout():
    clear_login()
    db.session.commit()
    if request.path == "/api/logout":
        return jsonify(success=True)
    return redirect("/admin-login" if request.path == "/admin-logout" else "/", 303)


def credentials(action):
    data = body()
    field = "username" if action.startswith("admin") else "email"
    identity = text(data, field, 254)
    if field == "email":
        identity = identity.lower()
        if not re.fullmatch(
            r"[a-z0-9][a-z0-9._+%-]{0,63}@"
            + re.escape(current_app.config["CAMPUS_DOMAIN"]),
            identity,
        ):
            abort(400, "Use a valid campus email.")
    throttle(action, identity.lower())
    return data, identity


def password(data, new=False):
    value = data.get("password")
    if (
        not isinstance(value, str)
        or not value.strip()
        or "\x00" in value
        or len(value) > 256
        or (new and len(value) < 12)
    ):
        abort(
            400,
            (
                "Choose a password of 12 to 256 characters."
                if new
                else "Invalid credentials."
            ),
        )
    try:
        value.encode()
    except UnicodeError:
        abort(400)
    return value


def find_account(email):
    return db.session.scalar(
        db.select(Account).where(func.lower(Account.email) == email)
    )


def valid(stored, supplied):
    supported = stored and stored.startswith(("scrypt:", "pbkdf2:"))
    try:
        return (
            check_password_hash(stored if supported else DUMMY, supplied) and supported
        )
    except ValueError:
        return False


@auth.post("/api/register")
def register():
    data, email = credentials("register")
    name = text(data, "name", 120)
    hashed = generate_password_hash(password(data, True))
    if not find_account(email):
        account = Account(name=name, email=email, password=hashed)
        account.user_profile = User(username=name)
        db.session.add(account)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if not find_account(email):
                raise
    return jsonify(success=True, message="If eligible, you can now sign in.")


@auth.post("/api/login")
def login():
    data, email = credentials("login")
    account = find_account(email)
    if not valid(account and account.password, password(data)) or account.is_banned:
        abort(401, "Invalid credentials.")
    if not account.user_profile:
        abort(401, "Invalid credentials.")
    admin = Admin.query.filter_by(user_id=account.user_profile.id).first()
    return sign_in(account, admin)


@auth.post("/api/admin-login")
def admin_login():
    data, name = credentials("admin_login")
    admin = Admin.query.filter_by(admin_username=name).first()
    if not valid(admin and admin.admin_password, password(data)):
        abort(401, "Invalid credentials.")
    if admin.user_id:
        user = db.session.get(User, admin.user_id)
        if not user or user.account.is_banned:
            abort(401, "Invalid credentials.")
    return sign_in(admin=admin)


@auth.post("/api/admin-register")
def admin_register():
    data, name = credentials("admin_register")
    expected = current_app.config["ADMIN_SETUP_KEY"]
    supplied = text(data, "setup_key", 512)
    if not expected or not hmac.compare_digest(expected.encode(), supplied.encode()):
        abort(403)
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,64}", name):
        abort(400, "Invalid username.")
    hashed = generate_password_hash(password(data, True))
    if not Admin.query.filter_by(admin_username=name).first():
        db.session.add(Admin(admin_username=name, admin_password=hashed))
        db.session.commit()
    return jsonify(success=True, message="If eligible, you can now sign in.")


@auth.post("/api/forgot-password")
def forgot():
    _, email = credentials("forgot")
    previous = session.pop("recovery", None)
    if previous:
        db.session.execute(
            db.delete(State).where(State.kind == "grant", State.key == digest(previous))
        )
        db.session.commit()
    account = db.session.scalar(
        db.select(Account).where(func.lower(Account.email) == email).with_for_update()
    )
    code = f"{secrets.randbelow(1000000):06d}"
    if account and not account.is_banned:
        # A new request cancels both pending codes and verified grants.
        db.session.execute(
            db.delete(State).where(
                State.account_id == account.id, State.kind.in_(("code", "grant"))
            )
        )
        db.session.add(
            State(
                key=digest("code:" + email + ":" + code),
                account_id=account.id,
                kind="code",
                expires=datetime.utcnow() + timedelta(minutes=10),
            )
        )
        db.session.commit()
        deliver(
            Email(
                subject="Lost and Found password reset",
                recipients=[email],
                body=f"Your verification code expires in ten minutes: {code}",
            )
        )
    return jsonify(
        success=True, message="If eligible, you will receive a verification code."
    )


def consume(kind, key, email):
    # DELETE ... RETURNING makes successful consumption atomic across requests.
    account = db.session.scalar(
        db.delete(State)
        .where(
            State.kind == kind,
            State.key == key,
            State.expires > datetime.utcnow(),
            State.account_id.in_(
                db.select(Account.id).where(
                    func.lower(Account.email) == email, Account.is_banned.is_(False)
                )
            ),
        )
        .returning(State.account_id)
    )
    if account is None:
        abort(400, "Invalid or expired recovery request.")
    return account


@auth.post("/api/verify-reset-code")
def verify():
    data, email = credentials("verify")
    code = text(data, "code", 6)
    if not re.fullmatch("[0-9]{6}", code):
        abort(400, "Invalid or expired recovery request.")
    account = consume("code", digest("code:" + email + ":" + code), email)
    grant = secrets.token_urlsafe(32)
    db.session.add(
        State(
            key=digest(grant),
            kind="grant",
            account_id=account,
            expires=datetime.utcnow() + timedelta(minutes=5),
        )
    )
    db.session.commit()
    session["recovery"] = grant
    return jsonify(success=True)


@auth.post("/api/reset-password")
def reset():
    data, email = credentials("reset")
    value = password(data, True)
    account = consume("grant", digest(session.get("recovery", "")), email)
    db.session.get(Account, account).password = generate_password_hash(value)
    revoke(account)
    clear_login()
    db.session.commit()
    return jsonify(success=True, message="Password updated.")
