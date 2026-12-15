"""Bound untrusted form fields and store only re-encoded photographs."""

import io
import re
import uuid
from datetime import datetime
from pathlib import Path
from flask import abort, current_app, request
from PIL import Image, ImageOps

CATEGORIES = {"Accessories", "Apparel", "Books", "Electronics", "Other"}
LOCATIONS = {
    "Buley Library",
    "Engleman Hall",
    "Jennings Hall",
    "Morrill Hall",
    "Student Center",
    "Farnham Hall",
    "Outside / Grounds",
    "Other",
    "A Resident Hall",
    "Outside/Grounds",
}
REASONS = {"False Claim", "Inappropriate Content", "Personal Information"}


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    return data


def text(data, key, limit, optional=False):
    raw = data.get(key, "")
    if not isinstance(raw, str) or "\x00" in raw or len(raw) > limit:
        abort(400, "Invalid " + key + ".")
    try:
        raw.encode()
    except UnicodeError:
        abort(400)
    value = raw.strip()
    if not value and not optional:
        abort(400, "Missing " + key + ".")
    return value


def integer(value):
    if type(value) is int and 0 < value <= 2147483647:
        return value
    if isinstance(value, str) and re.fullmatch("[1-9][0-9]{0,9}", value):
        return integer(int(value))
    abort(400)


def listing(post, creating):
    form = request.form
    post.item_name = text(form, "title" if creating else "item_name", 120)
    post.description = text(form, "description", 150)
    post.category = text(form, "category", 100)
    post.location = text(form, "location", 255)
    if post.category not in CATEGORIES or post.location not in LOCATIONS:
        abort(400, "Invalid category or location.")
    date = text(form, "date_found", 10)
    try:
        post.post_date = datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        abort(400, "Invalid date.")
    if post.post_date > datetime.utcnow() or len(date) != 10:
        abort(400, "Invalid date.")


def photograph():
    upload = request.files.get("image")
    if not upload or not upload.filename:
        return None
    filename = upload.filename
    formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}
    expected = formats.get(Path(filename).suffix.lower())
    if not expected or any(c in filename for c in ("/", "\\", "\x00")):
        abort(400, "Choose a JPEG or PNG.")
    data = upload.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        abort(413)
    try:
        with Image.open(io.BytesIO(data), formats=[expected]) as image:
            if image.width * image.height > 12_000_000 or getattr(
                image, "is_animated", False
            ):
                abort(400, "Use a still image under 12 megapixels.")
            image.load()
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.info.clear()
    except (ValueError, SyntaxError, OSError, Image.DecompressionBombError):
        abort(400, "Invalid image.")
    name = uuid.uuid4().hex + ".jpg"
    directory = Path(current_app.config["UPLOAD_FOLDER"])
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / name).open("xb") as output:
        try:
            clean.save(output, "JPEG", quality=88)
        except OSError:
            remove_photo("images/" + name)
            raise
    return "images/" + name


def remove_photo(url):
    if url and re.fullmatch(r"images/[a-f0-9]{32}\.jpg", url):
        try:
            (Path(current_app.config["UPLOAD_FOLDER"]) / Path(url).name).unlink(
                missing_ok=True
            )
        except OSError:
            current_app.logger.warning("Unable to remove a listing photo")
