
"""Create the complete initial MILK MAID database schema.

This migration is intended for a completely new, empty database.
It must not be run against the existing live database.
"""

from alembic import op

from database import Base
import models  # noqa: F401


revision = "001_additive_features"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """Create every table and index defined in the initial models."""
    Base.metadata.create_all(bind=op.get_bind())


def downgrade():
    """Remove the complete schema created by this initial migration."""
    Base.metadata.drop_all(bind=op.get_bind())
