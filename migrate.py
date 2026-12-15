"""Run forward migrations on the current application's database."""

from pathlib import Path
from alembic import command
from alembic.config import Config
from models import db


def initialize(revision="head", *, restrict_portal=False):
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parent / "migrations")
    )
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)
        if restrict_portal:
            # Compose grants DML on new tables. Keep migration state read-only for web.
            connection.exec_driver_sql(
                "REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM portal"
            )


def main(*, restrict_portal=False):
    from app import create_app

    with create_app().app_context():
        initialize(restrict_portal=restrict_portal)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--compose", action="store_true", help="Apply Compose role grants")
    main(restrict_portal=parser.parse_args().compose)
