from flask import Blueprint
from flask import abort, g, jsonify, render_template, session
from models import Admin, Feedback, Report, db
from security import revoke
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
        email=user.account.email,
        nickname=user.nickname,
        pronouns=user.pronouns,
    )
