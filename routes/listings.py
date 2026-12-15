from flask import Blueprint
from flask import (
    abort,
    current_app,
    g,
    jsonify,
    render_template,
    request,
    send_from_directory,
)
from models import db, Post
from services.listings import (
    owned,
    save,
    delete_post,
    set_claim,
    search,
    serialize,
)
from validation import integer

bp = Blueprint("listings", __name__)


@bp.get("/dashboard")
def dashboard():
    return render_template(
        "dashboard.html",
        posts=Post.query.order_by(Post.post_date.desc(), Post.id.desc()).all(),
    )


@bp.get("/listing-info")
def listing_info():
    return render_template(
        "listing_info.html", post=db.get_or_404(Post, integer(request.args.get("id")))
    )


@bp.get("/createlisting")
def create_listing():
    return render_template("createlisting.html")


@bp.get("/my_listings")
def my_listings():
    return render_template(
        "my_listings.html",
        listings=Post.query.filter_by(user_id=g.user.id)
        .order_by(Post.post_date.desc())
        .all(),
    )


@bp.get("/edit_listing")
def edit_listing():
    return render_template(
        "edit_listing.html", post=owned(integer(request.args.get("edit")))
    )


@bp.get("/images/<name>")
def photo(name):
    if not Post.query.filter_by(image_url="images/" + name).first():
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], name)


@bp.get("/api/listings/feed")
def api_listings_feed():
    since = request.args.get("since_id", 0, type=int)
    posts = Post.query.order_by(Post.id.desc()).all()
    return jsonify(
        new_posts=[
            dict(
                id=p.id,
                item_name=p.item_name,
                listing_type=p.listing_type,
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


@bp.post("/api/listings", defaults={"post_id": None})
@bp.post("/listings/update/<int:post_id>")
@bp.post("/api/listings/update/<int:post_id>")
@bp.patch("/api/listings/<int:post_id>")
def save_listing(post_id):
    post = save(post_id)
    return jsonify(success=True, id=post.id, listing=serialize(post))


@bp.post("/api/listings/claim/<int:post_id>")
def api_claim_listing(post_id):
    set_claim(owned(post_id), True)
    return jsonify(success=True)


@bp.post("/api/listings/unclaim/<int:post_id>")
def api_unclaim_listing(post_id):
    set_claim(owned(post_id), False)
    return jsonify(success=True)


@bp.delete("/api/listings/<int:id>")
@bp.post("/delete-listing/<int:id>")
def delete_listing(id):
    delete_post(owned(id))
    return jsonify(success=True)


@bp.get("/api/listings")
def browse():
    return jsonify(search())


@bp.get("/api/listings/<int:post_id>")
def detail(post_id):
    return jsonify(listing=serialize(db.get_or_404(Post, post_id)))
