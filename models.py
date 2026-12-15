from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


# DATABASE MODELS (TABLES)


class Account(db.Model):
    __tablename__ = "account"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_banned = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_profile = db.relationship(
        "User", backref="account", uselist=False, cascade="all, delete-orphan"
    )


class User(db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey("account.id"), nullable=False)
    username = db.Column(db.String(255), nullable=False)
    student_id = db.Column(db.Integer, unique=True)
    nickname = db.Column(db.String(255), nullable=True)
    pronouns = db.Column(db.String(100), nullable=True)

    posts = db.relationship("Post", backref="author", cascade="all, delete-orphan")
    sent_messages = db.relationship(
        "Message",
        foreign_keys="Message.sender_id",
        backref="sender",
        cascade="all, delete-orphan",
    )
    received_messages = db.relationship(
        "Message",
        foreign_keys="Message.receiver_id",
        backref="receiver",
        cascade="all, delete-orphan",
    )


class Admin(db.Model):
    __tablename__ = "admin"
    id = db.Column(db.Integer, primary_key=True)
    # nullable so admins don't require a student account
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    admin_username = db.Column(db.String(255), unique=True, nullable=False)
    admin_password = db.Column(db.String(255), nullable=False)


class Post(db.Model):
    __tablename__ = "post"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_date = db.Column(db.DateTime, default=datetime.utcnow)
    item_name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(100))
    location = db.Column(db.String(255))
    image_url = db.Column(db.String(500))
    is_claimed = db.Column(db.Boolean, default=False)
    claimed_at = db.Column(db.DateTime, nullable=True)
    listing_type = db.Column(
        db.String(5), db.CheckConstraint("listing_type IN ('lost','found')")
    )
    color = db.Column(db.String(40))

    reports = db.relationship("Report", backref="post", cascade="all, delete-orphan")
    messages = db.relationship("Message", backref="post", cascade="all, delete-orphan")


class Message(db.Model):
    __tablename__ = "message"
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    message_text = db.Column(db.Text, nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    # links message to the listing it's about
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=True)


class Report(db.Model):
    __tablename__ = "report"
    id = db.Column(db.Integer, primary_key=True)
    reporting_email = db.Column(db.String(255), nullable=False)
    reportee_email = db.Column(db.String(255), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    reason = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(50), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Feedback(db.Model):
    __tablename__ = "feedback"
    id = db.Column(db.Integer, primary_key=True)
    user_email = db.Column(db.String(255))
    rating = db.Column(db.Integer)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SecurityState(db.Model):
    """Expiring, hashed session IDs, reset credentials and throttle counters."""

    __tablename__ = "security_state"
    key = db.Column(db.String(64), primary_key=True)
    kind = db.Column(db.String(12), nullable=False)
    account_id = db.Column(db.Integer, db.ForeignKey("account.id"), index=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("admin.id"), index=True)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    expires = db.Column(db.DateTime, index=True, nullable=False)


class Claim(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(
        db.Integer, db.ForeignKey("post.id", ondelete="CASCADE"), nullable=False
    )
    requester_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    state = db.Column(db.String(10), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        db.CheckConstraint("state IN ('pending','approved','rejected','closed')"),
    )


db.Index("ix_owner", Post.user_id, Post.post_date)
db.Index("ix_filter", Post.listing_type, Post.is_claimed, Post.post_date)
db.Index("ix_thread", Message.post_id, Message.sender_id, Message.receiver_id)
db.Index("uq_profile", User.account_id, unique=True)
db.Index("ix_requester", Claim.requester_id)
for state, keys in [
    ("pending", [Claim.post_id, Claim.requester_id]),
    ("approved", [Claim.post_id]),
]:
    condition = Claim.state == state
    db.Index(
        "uq_" + state,
        *keys,
        unique=True,
        sqlite_where=condition,
        postgresql_where=condition
    )
