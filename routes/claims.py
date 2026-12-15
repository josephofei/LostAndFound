from flask import Blueprint, g, jsonify
from services.claims import request_claim, visible, serialize, decide
from services.listings import paginate
from validation import body

bp = Blueprint("claims", __name__)


@bp.post("/api/listings/<int:post_id>/claims")
def submit(post_id):
    return jsonify(claim=serialize(request_claim(post_id, g.user.id))), 201


@bp.get("/api/claims")
def claims():
    return jsonify(paginate(visible(g.user.id), serialize))


@bp.patch("/api/claims/<int:claim_id>")
def decision(claim_id):
    return jsonify(claim=serialize(decide(claim_id, g.user.id, body().get("state"))))
