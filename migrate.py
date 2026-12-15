"""Add known missing columns and tables. Never drop or rebuild tables."""

from sqlalchemy import inspect, text
from models import db


def initialize():
    columns = {
        "post": {"claimed_at": "TIMESTAMP"},
        "account": {"created_at": "TIMESTAMP"},
        "user": {"nickname": "VARCHAR(255)", "pronouns": "VARCHAR(100)"},
        "report": {"reason": "VARCHAR(255)"},
    }
    with db.engine.begin() as conn:
        inspector = inspect(conn)
        for table in db.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            existing = {
                column["name"]: column for column in inspector.get_columns(table.name)
            }
            missing = set(table.columns.keys()) - existing.keys()
            unsupported = missing - columns.get(table.name, {}).keys()
            if unsupported:
                raise RuntimeError(
                    f"Manual migration required for {table.name}: {sorted(unsupported)}"
                )
            if table.name == "admin" and not existing["user_id"]["nullable"]:
                raise RuntimeError(
                    "Legacy admin.user_id must be made nullable in a reviewed migration"
                )
            for field in missing:
                sql_type = columns[table.name][field]
                conn.execute(
                    text(f'ALTER TABLE "{table.name}" ADD COLUMN "{field}" {sql_type}')
                )
        db.metadata.create_all(conn)


if __name__ == "__main__":
    from app import app

    with app.app_context():
        initialize()
        print("Schema ready")
