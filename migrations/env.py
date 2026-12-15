from alembic import context
from models import db

context.configure(
    connection=context.config.attributes["connection"], target_metadata=db.metadata
)
with context.begin_transaction():
    context.run_migrations()
