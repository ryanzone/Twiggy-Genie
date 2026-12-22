"""How Alembic connects to the database and finds our tables."""

# Alembic applies database changes in numbered steps ("migrations").
# It runs this file for every command.
from alembic import context

from app import config
from app.db import make_engine
from app.models import Base, UTCDateTime

# Tests pass their own URL; otherwise use DATABASE_URL.
url = context.config.get_main_option("sqlalchemy.url") or config.DATABASE_URL


def render_item(type_, obj, autogen_context):
    """Write our UTCDateTime as a plain DateTime so migrations never import app code."""
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


# Alembic can also print SQL without connecting; we do not need that.
if context.is_offline_mode():
    raise SystemExit("Offline (SQL script) mode is not supported.")

# Open a connection to the chosen database.
engine = make_engine(url)
with engine.connect() as connection:
    # target_metadata is our models, so Alembic can compare them with the database.
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_item=render_item,
        render_as_batch=True,  # lets later ALTER TABLE migrations work on SQLite
    )
    # All steps succeed together or none are kept.
    with context.begin_transaction():
        context.run_migrations()
# Close the connections.
engine.dispose()
