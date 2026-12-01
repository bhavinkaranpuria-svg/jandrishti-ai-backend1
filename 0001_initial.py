"""Create initial JanDrishti schema."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Keep migrations in sync with app/models/entities.py. For new installs,
    # the complete metadata is created here via Alembic autogenerate in future revisions.
    from app.core.database import Base
    from app import models  # noqa: F401
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade():
    from app.core.database import Base
    from app import models  # noqa: F401
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
