from flask import Blueprint, request, abort, g, jsonify
from models import Claim, Post, db, User
from services.claims import request_claim, visible, serialize, decide
from services.listings import paginate
from validation import body

bp = Blueprint("claims", __name__)


@bp.post("/api/listings/<int:post_id>/claims")
def submit(post_id):
    return jsonify(claim=serialize(request_claim(post_id, g.user.id))), 201


@bp.get("/api/claims")
def claims():
    stmt = visible(g.user.id)
    direction = request.args.get("direction")
    if direction == "incoming":
        stmt = stmt.where(Post.user_id == g.user.id)
    elif direction == "outgoing":
        stmt = stmt.where(Claim.requester_id == g.user.id)
    elif direction:
        abort(400)

    def details(c):
        post = db.session.get(Post, c.post_id)
        return dict(
            **serialize(c),
            title=post.item_name,
            listing_type=post.listing_type,
            requester=db.session.get(User, c.requester_id).account.name
        )

    return jsonify(paginate(stmt, details))


@bp.patch("/api/claims/<int:claim_id>")
def decision(claim_id):
    return jsonify(claim=serialize(decide(claim_id, g.user.id, body().get("state"))))
