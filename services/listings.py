from datetime import datetime, timedelta
import click
from flask import abort, g, request
from sqlalchemy.exc import SQLAlchemyError
from models import db, Post, Message, SecurityState, Claim
from validation import (
    listing,
    photograph,
    remove_photo,
    text,
    integer,
    CATEGORIES,
    LOCATIONS,
)


def owned(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != g.user.id:
        abort(403)
    return post


def save(post_id):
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
    return post


def set_claim(post, claimed):
    post = lock_post(post.id)
    close_requests(post.id, claimed)
    if claimed and not post.claimed_at:
        post.claimed_at = datetime.utcnow()
    if not claimed:
        post.claimed_at = None
    post.is_claimed = claimed
    db.session.commit()


def retire(post):
    # Retain conversations for their participants only after a listing is removed.
    Message.query.filter_by(post_id=post.id).update({"post_id": None})
    db.session.delete(post)


def delete_post(post):
    image = post.image_url
    retire(post)
    db.session.commit()
    remove_photo(image)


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


def serialize(p):
    return dict(
        id=p.id,
        user_id=p.user_id,
        item_name=p.item_name,
        description=p.description,
        listing_type=p.listing_type or "unspecified",
        category=p.category,
        location=p.location,
        color=p.color,
        status="claimed" if p.is_claimed else "active",
        date_found=p.post_date.date().isoformat() if p.post_date else None,
        image_url=p.image_url,
    )


def paginate(stmt, encode):
    page = integer(request.args.get("page", 1))
    size = integer(request.args.get("per_page", 20))
    if size > 50 or page > 100000:
        abort(400)
    result = db.paginate(stmt, page=page, per_page=size, error_out=False)
    return dict(
        items=[encode(row) for row in result.items],
        page=page,
        per_page=size,
        total=result.total,
        pages=result.pages,
    )


def search():
    args = request.args
    stmt = db.select(Post)
    if args.get("mine") == "1":
        stmt = stmt.where(Post.user_id == g.user.id)
    for key, values, column in [
        ("category", CATEGORIES, Post.category),
        ("location", LOCATIONS, Post.location),
        ("listing_type", {"lost", "found", "unspecified"}, Post.listing_type),
    ]:
        if key in args:
            value = args[key]
            if value not in values:
                abort(400)
            stmt = stmt.where(column == (None if value == "unspecified" else value))
    if "status" in args:
        if args["status"] not in ("active", "claimed"):
            abort(400)
        stmt = stmt.where(
            Post.is_claimed.is_(True)
            if args["status"] == "claimed"
            else Post.is_claimed.is_not(True)
        )
    if "color" in args:
        stmt = stmt.where(db.func.lower(Post.color) == text(args, "color", 40).lower())
    q = text(args, "q", 120, True)
    if q:
        stmt = stmt.where(
            db.or_(
                *(
                    col.icontains(q, autoescape=True)
                    for col in (
                        Post.item_name,
                        Post.description,
                        Post.location,
                        Post.color,
                        Post.category,
                    )
                )
            )
        )
    orders = {
        "oldest": (Post.post_date, Post.id),
        "newest": (Post.post_date.desc(), Post.id.desc()),
        "title": (db.func.lower(Post.item_name), Post.id),
    }
    order = orders.get(args.get("sort", "newest"))
    if not order:
        abort(400)
    return paginate(stmt.order_by(*order), serialize)


def lock_post(post_id):
    # Acquire a write lock even on SQLite before inspecting claim state.
    result = db.session.execute(
        db.update(Post).where(Post.id == post_id).values(is_claimed=Post.is_claimed)
    )
    if result.rowcount != 1:
        abort(404)
    return db.session.get(Post, post_id, populate_existing=True)


def close_requests(post_id, claimed):
    states = ["pending"] if claimed else ["approved"]
    Claim.query.filter(Claim.post_id == post_id, Claim.state.in_(states)).update(
        dict(state="closed")
    )
