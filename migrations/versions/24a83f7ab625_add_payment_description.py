"""Add payment description when upgrading an older schema.

Revision ID: 24a83f7ab625
Revises: ec16c02d6409
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "24a83f7ab625"
down_revision: Union[str, Sequence[str], None] = "ec16c02d6409"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("payments")}
    if "description" not in columns:
        op.add_column("payments", sa.Column("description", sa.String(length=255), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("payments")}
    if "description" in columns:
        op.drop_column("payments", "description")
