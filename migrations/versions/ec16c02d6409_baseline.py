"""Initial schema snapshot.

Revision ID: ec16c02d6409
Revises:
"""
from typing import Sequence, Union

from alembic import op

revision: str = "ec16c02d6409"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The baseline snapshot creates the complete initial application schema.
    # Later revisions remain safe for databases already created by older builds.
    from app.database import Base
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    from app.database import Base
    from app import models  # noqa: F401

    Base.metadata.drop_all(bind=op.get_bind())
