from flask import Blueprint
from flask import abort, g, jsonify, render_template
from models import db, Feedback, Report, Post
from validation import body, text, integer, REASONS

bp = Blueprint("community", __name__)


@bp.get("/feedback")
def feedback():
    return render_template("feedback.html")


@bp.post("/api/feedback")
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


@bp.post("/api/report")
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
