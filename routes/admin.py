from flask import Blueprint, request, g
from validation import text
from flask import abort, jsonify, render_template
from models import Account, Post, Report, Feedback, db
from security import revoke
from validation import body
from services.listings import delete_post, set_claim, paginate, serialize

bp = Blueprint("admin", __name__)


@bp.get("/admin")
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


@bp.delete("/api/admin/listings/<int:post_id>")
@bp.post("/api/admin/delete-post/<int:post_id>")
def admin_delete_post(post_id):
    delete_post(db.get_or_404(Post, post_id))
    return jsonify(success=True)


@bp.post("/api/admin/toggle-ban/<int:account_id>")
def admin_toggle_ban(account_id):
    account = db.get_or_404(Account, account_id)
    account.is_banned = not account.is_banned
    revoke(account_id)
    db.session.commit()
    return jsonify(success=True, message="User status updated")


@bp.post("/api/admin/toggle-claimed/<int:post_id>")
def admin_toggle_claimed(post_id):
    post = db.get_or_404(Post, post_id)
    set_claim(post, not post.is_claimed)
    return jsonify(success=True)


@bp.get("/api/admin/stats")
def stats():
    return jsonify(
        username=g.admin.admin_username,
        total_users=Account.query.count(),
        banned_users=Account.query.filter_by(is_banned=True).count(),
        total_posts=Post.query.count(),
        claimed_posts=Post.query.filter_by(is_claimed=True).count(),
        total_reports=Report.query.count(),
        total_feedback=Feedback.query.count(),
    )


@bp.get("/api/admin/users")
def users():
    return jsonify(
        paginate(
            db.select(Account)
            .where(
                Account.name.icontains(
                    text(request.args, "q", 120, True), autoescape=True
                )
            )
            .order_by(Account.id),
            lambda a: dict(id=a.id, name=a.name, is_banned=bool(a.is_banned)),
        )
    )


@bp.patch("/api/admin/users/<int:account_id>")
def ban(account_id):
    flag = body().get("is_banned")
    if type(flag) is not bool:
        abort(400)
    account = db.get_or_404(Account, account_id)
    account.is_banned = flag
    if flag:
        revoke(account_id)
    db.session.commit()
    return jsonify(is_banned=flag)


@bp.get("/api/admin/listings")
def listings():
    return jsonify(paginate(db.select(Post).order_by(Post.id.desc()), serialize))


@bp.patch("/api/admin/listings/<int:post_id>")
def moderate(post_id):
    status = body().get("status")
    if status not in ("active", "claimed"):
        abort(400)
    set_claim(db.get_or_404(Post, post_id), status == "claimed")
    return jsonify(status=status)


@bp.get("/api/admin/reports")
def reports():
    return jsonify(
        paginate(
            db.select(Report).order_by(Report.id.desc()),
            lambda r: dict(
                id=r.id,
                post_id=r.post_id,
                title=r.post.item_name,
                reason=r.reason,
                status=r.status,
                date=r.created_at,
            ),
        )
    )


@bp.get("/api/admin/feedback")
def feedback():
    return jsonify(
        paginate(
            db.select(Feedback).order_by(Feedback.id.desc()),
            lambda f: dict(
                id=f.id, rating=f.rating, comment=f.comment, date=f.created_at
            ),
        )
    )
