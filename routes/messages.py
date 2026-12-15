from flask import Blueprint
from flask import abort, g, jsonify, render_template, request
from flask_mail import Message as Email
from delivery import deliver
from models import User, Post, db, Message
from validation import integer, body, text

bp = Blueprint("messages", __name__)


@bp.get("/messages")
def messages():
    return render_template("messages.html")


@bp.get("/api/conversations")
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


@bp.route("/api/messages/<int:post_id>", methods=["GET", "POST"])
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
