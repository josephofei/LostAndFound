"""Run forward migrations on the current application's database."""

from pathlib import Path
from alembic import command
from alembic.config import Config
from models import db


def initialize(revision="head"):
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parent / "migrations")
    )
    with db.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)


def main():
    from app import create_app

    with create_app().app_context():
        initialize()


if __name__ == "__main__":
    main()
