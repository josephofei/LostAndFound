"""Campus portal. Schema changes are explicit, never run during import."""

import os
from datetime import datetime, timedelta
from pathlib import Path
import click
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    send_from_directory,
)
from flask_mail import Message as Email
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import make_url
from sqlalchemy import event
from werkzeug.exceptions import HTTPException
from models import (
    db,
    Account,
    User,
    Admin,
    Feedback,
    Message,
    Post,
    Report,
    SecurityState,
)
from security import auth, protect, revoke
from validation import body, integer, text, listing, photograph, remove_photo, REASONS
from delivery import deliver, mail

load_dotenv()
app = Flask(__name__)
production = os.getenv("APP_ENV", "production") not in {"local", "test"}
key = os.environ.get("SECRET_KEY", "")
if len(key.strip()) < 32:
    raise RuntimeError("Configure a random SECRET_KEY of at least 32 characters")
admin_key = os.getenv("ADMIN_SETUP_KEY", "")
if admin_key and (len(admin_key.strip()) < 24 or key == admin_key):
    raise RuntimeError(
        "Use a separate random administrator key of at least 24 characters"
    )
url = os.getenv("DATABASE_URL", "sqlite:///development.sqlite3")
if url.startswith("postgres://"):
    url = url.replace("postgres://", "postgresql://", 1)
database_url = make_url(url)
if (
    database_url.get_backend_name() == "sqlite"
    and Path(database_url.database or "").name == "inspection.sqlite3"
):
    raise RuntimeError(
        "Inspection archive protected. Start the separate database with python dev.py."
    )
app.config.update(
    SECRET_KEY=key,
    ADMIN_SETUP_KEY=admin_key,
    DEBUG=False,
    SESSION_COOKIE_SECURE=production,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    SESSION_REFRESH_EACH_REQUEST=False,
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,
    UPLOAD_FOLDER=str(Path(app.instance_path) / "uploads"),
    MAIL_SERVER="smtp.gmail.com",
    MAIL_PORT=587,
    MAIL_USE_TLS=True,
    MAIL_USERNAME=os.getenv("MAIL_USERNAME"),
    MAIL_PASSWORD=os.getenv("MAIL_PASSWORD"),
    MAIL_DEFAULT_SENDER=os.getenv("MAIL_USERNAME") or "offline@example.invalid",
    MAIL_SUPPRESS_SEND=not (production and os.getenv("ENABLE_MAIL") == "1"),
    SQLALCHEMY_DATABASE_URI=url,
    SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "hide_parameters": True},
)
if not app.config["MAIL_SUPPRESS_SEND"] and not (
    app.config["MAIL_USERNAME"] and app.config["MAIL_PASSWORD"]
):
    raise RuntimeError("Email requires SMTP configuration")
db.init_app(app)
with app.app_context():
    if db.engine.name == "sqlite":

        @event.listens_for(db.engine, "connect")
        def sqlite_integrity(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")


mail.init_app(app)
protect(app)
app.register_blueprint(auth)


@app.errorhandler(HTTPException)
def http_error(error):
    return (
        jsonify(success=False, message=error.description, error=error.name),
        error.code,
    )


@app.errorhandler(SQLAlchemyError)
def database_error(error):
    db.session.rollback()
    app.logger.error("Database operation failed (%s)", type(error).__name__)
    return jsonify(success=False, message="Database operation failed."), 500


@app.after_request
def private(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "same-origin",
        }
    )
    return response


@app.context_processor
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


@app.get("/")
def login():
    return render_template("login.html")


@app.get("/register")
def register():
    return render_template("register.html")


@app.get("/forgot-password")
def forgot_password():
    return render_template("forgotpassword.html")


@app.get("/profile")
def profile():
    user = g.user
    account = user.account
    return render_template(
        "profile.html",
        username=account.name,
        email=account.email,
        member_since=(
            account.created_at.strftime("%B %d, %Y") if account.created_at else ""
        ),
        nickname=user.nickname or "",
        pronouns=user.pronouns or "",
    )


@app.post("/api/profile/update")
def api_profile_update():
    data = body()
    user = g.user
    user.nickname = text(data, "nickname", 255, True) or None
    user.pronouns = text(data, "pronouns", 100, True) or None
    db.session.commit()
    return jsonify(
        success=True, nickname=user.nickname or "", pronouns=user.pronouns or ""
    )


@app.post("/api/profile/delete-account")
def api_profile_delete_account():
    user = g.user
    if Admin.query.filter_by(user_id=user.id).first():
        abort(409, "Unlink the administrator role before deleting this account.")
    account = user.account
    photos = [post.image_url for post in user.posts]
    revoke(account.id)
    db.session.execute(
        db.delete(Report).where(
            (Report.reporting_email == account.email)
            | (Report.reportee_email == account.email)
        )
    )
    db.session.execute(db.delete(Feedback).where(Feedback.user_email == account.email))
    db.session.delete(account)
    db.session.commit()
    session.clear()
    for photo in photos:
        remove_photo(photo)
    return jsonify(success=True)


@app.get("/dashboard")
def dashboard():
    return render_template(
        "dashboard.html",
        posts=Post.query.order_by(Post.post_date.desc(), Post.id.desc()).all(),
    )


@app.get("/listing-info")
def listing_info():
    return render_template(
        "listing_info.html", post=db.get_or_404(Post, integer(request.args.get("id")))
    )


@app.get("/createlisting")
def create_listing():
    return render_template("createlisting.html")


@app.get("/my_listings")
def my_listings():
    return render_template(
        "my_listings.html",
        listings=Post.query.filter_by(user_id=g.user.id)
        .order_by(Post.post_date.desc())
        .all(),
    )


def owned(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != g.user.id:
        abort(403)
    return post


@app.get("/edit_listing")
def edit_listing():
    return render_template(
        "edit_listing.html", post=owned(integer(request.args.get("edit")))
    )


@app.get("/images/<name>")
def photo(name):
    if not Post.query.filter_by(image_url="images/" + name).first():
        abort(404)
    return send_from_directory(app.config["UPLOAD_FOLDER"], name)


@app.get("/api/listings/feed")
def api_listings_feed():
    since = request.args.get("since_id", 0, type=int)
    posts = Post.query.order_by(Post.id.desc()).all()
    return jsonify(
        new_posts=[
            dict(
                id=p.id,
                item_name=p.item_name,
                category=p.category or "",
                location=p.location or "",
                image_url=p.image_url,
                is_claimed=p.is_claimed,
            )
            for p in posts
            if p.id > since
        ],
        active_ids=[p.id for p in posts],
    )


@app.post("/api/listings", defaults={"post_id": None})
@app.post("/listings/update/<int:post_id>")
@app.post("/api/listings/update/<int:post_id>")
def save_listing(post_id):
    post = Post(user_id=g.user.id) if post_id is None else owned(post_id)
    listing(post, post_id is None)
    old = post.image_url
    new = photograph()
    if new:
        post.image_url = new
    try:
        db.session.add(post)
        db.session.commit()
    except SQLAlchemyError:
        remove_photo(new)
        raise
    if new:
        remove_photo(old)
    return jsonify(success=True, id=post.id)


def set_claim(post, claimed):
    if claimed and not post.claimed_at:
        post.claimed_at = datetime.utcnow()
    if not claimed:
        post.claimed_at = None
    post.is_claimed = claimed
    db.session.commit()
    return jsonify(success=True, message="Post status updated")


@app.post("/api/listings/claim/<int:post_id>")
def api_claim_listing(post_id):
    return set_claim(owned(post_id), True)


@app.post("/api/listings/unclaim/<int:post_id>")
def api_unclaim_listing(post_id):
    return set_claim(owned(post_id), False)


def retire(post):
    # Retain conversations for their participants only after a listing is removed.
    Message.query.filter_by(post_id=post.id).update({"post_id": None})
    db.session.delete(post)


def delete_post(post):
    image = post.image_url
    retire(post)
    db.session.commit()
    remove_photo(image)
    return jsonify(success=True, message="Post deleted")


@app.post("/delete-listing/<int:id>")
def delete_listing(id):
    return delete_post(owned(id))


@app.get("/messages")
def messages():
    return render_template("messages.html")


@app.get("/feedback")
def feedback():
    return render_template("feedback.html")


@app.post("/api/feedback")
def api_feedback():
    data = body()
    rating = integer(data.get("rating"))
    if rating > 5:
        abort(400)
    db.session.add(
        Feedback(
            user_email=g.user.account.email,
            rating=rating,
            comment=text(data, "comment", 2000, True),
        )
    )
    db.session.commit()
    return jsonify(success=True)


@app.post("/api/report")
def api_report():
    data = body()
    post = db.get_or_404(Post, integer(data.get("post_id")))
    reason = text(data, "reason", 255)
    if post.user_id == g.user.id or reason not in REASONS:
        abort(400)
    db.session.add(
        Report(
            reporting_email=g.user.account.email,
            reportee_email=post.author.account.email,
            post_id=post.id,
            reason=reason,
        )
    )
    db.session.commit()
    return jsonify(success=True, message="Report submitted.")


@app.get("/api/conversations")
def api_conversations():
    uid = g.user.id
    rows = Message.query.filter(
        (Message.sender_id == uid) | (Message.receiver_id == uid)
    ).order_by(Message.timestamp.desc(), Message.id.desc())
    seen = set()
    results = []
    for msg in rows:
        peer = msg.receiver if msg.sender_id == uid else msg.sender
        key = (msg.post_id, peer.id)
        if key in seen:
            continue
        seen.add(key)
        results.append(
            dict(
                post_id=msg.post_id or 0,
                post_name=msg.post.item_name if msg.post else "General",
                other_user_id=peer.id,
                other_user_name=peer.account.name,
                last_message=msg.message_text,
                timestamp=msg.timestamp.isoformat() + "Z",
            )
        )
    return jsonify(results)


@app.route("/api/messages/<int:post_id>", methods=["GET", "POST"])
def api_messages(post_id):
    uid = g.user.id
    sending = request.method == "POST"
    data = body() if sending else request.args
    post = db.get_or_404(Post, post_id) if post_id else None
    peer = integer(data.get("receiver_id" if sending else "other_user_id"))
    if peer == uid:
        abort(400)
    thread = Message.query.filter(
        Message.post_id == (post_id or None),
        ((Message.sender_id == uid) & (Message.receiver_id == peer))
        | ((Message.sender_id == peer) & (Message.receiver_id == uid)),
    )
    # Only non-owners can start a conversation, and only with the owner.
    if post and post.user_id not in (uid, peer):
        abort(403)
    if (not post or post.user_id == uid) and not thread.first():
        abort(403)
    if sending:
        receiver = db.get_or_404(User, peer)
        if receiver.account.is_banned:
            abort(403)
        content = text(data, "text", 2000)
        db.session.add(
            Message(
                sender_id=uid,
                receiver_id=peer,
                post_id=post_id or None,
                message_text=content,
            )
        )
        address = receiver.account.email
        db.session.commit()
        deliver(
            Email(
                subject="New Lost and Found message",
                recipients=[address],
                body="Sign in to your campus Lost and Found inbox to reply.",
            )
        )
        return jsonify(success=True)
    return jsonify(
        [
            dict(
                id=m.id,
                text=m.message_text,
                sender_id=m.sender_id,
                receiver_id=m.receiver_id,
                timestamp=m.timestamp.isoformat() + "Z",
                is_mine=m.sender_id == uid,
            )
            for m in thread.order_by(Message.timestamp, Message.id)
        ]
    )


@app.get("/admin-login")
def admin_login_page():
    return render_template("admin_login.html")


@app.get("/admin-register")
def admin_register_page():
    return render_template("admin_register.html")


@app.get("/admin")
def admin_dashboard():
    users = Account.query.all()
    posts = Post.query.order_by(Post.post_date.desc()).all()
    reports = Report.query.order_by(Report.created_at.desc()).all()
    return render_template(
        "admin.html",
        users=users,
        posts=posts,
        reports=reports,
        feedbacks=Feedback.query.order_by(Feedback.created_at.desc()).all(),
        total_users=len(users),
        total_posts=len(posts),
        total_reports=len(reports),
        banned_users=sum(bool(a.is_banned) for a in users),
    )


@app.post("/api/admin/delete-post/<int:post_id>")
def admin_delete_post(post_id):
    return delete_post(db.get_or_404(Post, post_id))


@app.post("/api/admin/toggle-ban/<int:account_id>")
def admin_toggle_ban(account_id):
    account = db.get_or_404(Account, account_id)
    account.is_banned = not account.is_banned
    revoke(account_id)
    db.session.commit()
    return jsonify(success=True, message="User status updated")


@app.post("/api/admin/toggle-claimed/<int:post_id>")
def admin_toggle_claimed(post_id):
    post = db.get_or_404(Post, post_id)
    return set_claim(post, not post.is_claimed)


@app.cli.command("cleanup")
def cleanup():
    """Schedule once daily. Never run competing cleanup threads on import."""
    now = datetime.utcnow()
    expired = Post.query.filter(
        Post.is_claimed.is_(True), Post.claimed_at <= now - timedelta(days=30)
    ).all()
    photos = [p.image_url for p in expired]
    for post in expired:
        retire(post)
    db.session.execute(db.delete(SecurityState).where(SecurityState.expires <= now))
    db.session.commit()
    for image in photos:
        remove_photo(image)
    click.echo(f"Removed {len(expired)} claimed listings.")
