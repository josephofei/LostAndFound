"""Classify new listings only. NULL means no reliable historical classification."""

from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if bind.execute(
        sa.text('SELECT 1 FROM "user" GROUP BY account_id HAVING count(*)>1')
    ).first():
        raise RuntimeError("Resolve duplicate profiles before upgrading")
    cols = {c["name"] for c in inspector.get_columns("post")}
    if "listing_type" not in cols:
        op.add_column(
            "post",
            sa.Column(
                "listing_type",
                sa.String(5),
                sa.CheckConstraint("listing_type IN ('lost','found')"),
            ),
        )
    if "color" not in cols:
        op.add_column("post", sa.Column("color", sa.String(40)))
    if not inspector.has_table("claim"):
        op.create_table(
            "claim",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column(
                "post_id",
                sa.Integer,
                sa.ForeignKey("post.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "requester_id",
                sa.Integer,
                sa.ForeignKey("user.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("state", sa.String(10), nullable=False),
            sa.Column("created_at", sa.DateTime, nullable=False),
            sa.CheckConstraint("state IN ('pending','approved','rejected','closed')"),
        )
    for state, keys in [
        ("pending", ["post_id", "requester_id"]),
        ("approved", ["post_id"]),
    ]:
        where = sa.text(f"state = '{state}'")
        op.create_index(
            "uq_" + state,
            "claim",
            keys,
            unique=True,
            sqlite_where=where,
            postgresql_where=where,
            if_not_exists=True,
        )
    for name, table, keys in [
        ("ix_owner", "post", ["user_id", "post_date"]),
        ("ix_filter", "post", ["listing_type", "is_claimed", "post_date"]),
        ("ix_thread", "message", ["post_id", "sender_id", "receiver_id"]),
        ("uq_profile", "user", ["account_id"]),
        ("ix_requester", "claim", ["requester_id"]),
    ]:
        op.create_index(
            name, table, keys, unique=name == "uq_profile", if_not_exists=True
        )


def downgrade():
    raise RuntimeError("Forward only. Restore a verified backup.")
