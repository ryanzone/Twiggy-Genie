"""How Alembic connects to the database and finds our tables."""

# Alembic creates and changes database tables.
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


# We need a real database connection.
if context.is_offline_mode():
    raise SystemExit("Offline (SQL script) mode is not supported.")

# Connect to the database.
engine = make_engine(url)
with engine.connect() as connection:
    # Tell Alembic what our tables look like.
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_item=render_item,
        render_as_batch=True,  # lets later ALTER TABLE migrations work on SQLite
    )
    # Apply all changes, or none.
    with context.begin_transaction():
        context.run_migrations()
# Close the connection.
engine.dispose()
