from flask import Blueprint
from flask import abort, g, jsonify, render_template, session
from models import Admin, Feedback, Report, db
from security import revoke, throttle, valid, password
from werkzeug.security import generate_password_hash
from models import Account
from validation import body, text, remove_photo

bp = Blueprint("accounts", __name__)


@bp.get("/profile")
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


@bp.patch("/api/profile")
@bp.post("/api/profile/update")
def api_profile_update():
    data = body()
    user = g.user
    if "nickname" in data:
        user.nickname = text(data, "nickname", 255, True) or None
    if "pronouns" in data:
        user.pronouns = text(data, "pronouns", 100, True) or None
    db.session.commit()
    return jsonify(
        success=True, nickname=user.nickname or "", pronouns=user.pronouns or ""
    )


@bp.delete("/api/profile")
@bp.post("/api/profile/delete-account")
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


@bp.get("/api/profile")
def details():
    user = g.user
    return jsonify(
        id=user.id,
        name=user.account.name,
        member_since=(
            user.account.created_at.date().isoformat()
            if user.account.created_at
            else None
        ),
        account_type="Student",
        email=user.account.email,
        nickname=user.nickname,
        pronouns=user.pronouns,
    )


@bp.post("/api/profile/password")
def change_password():
    account_id = g.user.account_id
    throttle("change_password", str(account_id))
    data = body()
    current = password({"password": data.get("current_password")})
    new = password({"password": data.get("new_password")}, new=True)
    if new != data.get("confirmation") or new == current:
        abort(400, "Confirm a matching, different new password.")
    stored = db.session.scalar(
        db.select(Account.password).where(Account.id == account_id)
    )
    if not valid(stored, current):
        abort(403, "Current password is incorrect.")
    # Reject stale concurrent changes, including a reset from another session.
    result = db.session.execute(
        db.update(Account)
        .where(
            Account.id == account_id,
            Account.password == stored,
            Account.is_banned.is_not(True),
        )
        .values(password=generate_password_hash(new))
    )
    if result.rowcount != 1:
        abort(403, "Account changed. Sign in again.")
    revoke(account_id)
    db.session.commit()
    session.clear()
    return jsonify(success=True)
