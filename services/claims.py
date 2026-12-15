from datetime import datetime
from flask import abort
from models import Claim, Post, User, db
from services.listings import lock_post, close_requests


def serialize(c):
    return dict(
        id=c.id,
        post_id=c.post_id,
        requester_id=c.requester_id,
        state=c.state,
        created_at=c.created_at.isoformat() + "Z",
    )


def request_claim(post_id, uid):
    post = lock_post(post_id)
    if post.user_id == uid:
        abort(403)
    if (
        post.is_claimed
        or Claim.query.filter_by(
            post_id=post_id, requester_id=uid, state="pending"
        ).first()
    ):
        abort(409)
    claim = Claim(post_id=post_id, requester_id=uid)
    db.session.add(claim)
    db.session.commit()
    return claim


def visible(uid):
    return (
        db.select(Claim)
        .join(Post)
        .where((Post.user_id == uid) | (Claim.requester_id == uid))
        .order_by(Claim.id.desc())
    )


def decide(claim_id, uid, state):
    if state not in ("approved", "rejected"):
        abort(400)
    post_id = db.session.scalar(db.select(Claim.post_id).where(Claim.id == claim_id))
    if post_id is None:
        abort(404)
    post = lock_post(post_id)
    if post.user_id != uid:
        abort(403)
    claim = db.get_or_404(Claim, claim_id)
    if post.is_claimed or claim.state != "pending":
        abort(409)
    claim.state = state
    if state == "approved":
        requester = db.session.get(User, claim.requester_id)
        if not requester or requester.account.is_banned:
            abort(409)
        post.is_claimed = True
        post.claimed_at = datetime.utcnow()
        db.session.flush()
        close_requests(post_id, True)
    db.session.commit()
    return claim
