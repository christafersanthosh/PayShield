"""Allow reconciliation incidents without a linked payment and enforce unique journal references.

Revision ID: ba1dc6eb5a92
Revises: 24a83f7ab625
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "ba1dc6eb5a92"
down_revision: Union[str, Sequence[str], None] = "24a83f7ab625"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    incident_columns = {
        column["name"]: column
        for column in inspector.get_columns("incidents")
    }
    payment_id_column = incident_columns["payment_id"]
    if not payment_id_column["nullable"]:
        with op.batch_alter_table("incidents") as batch_op:
            batch_op.alter_column(
                "payment_id",
                existing_type=sa.String(length=50),
                nullable=True,
            )

    unique_constraints = inspector.get_unique_constraints("journal_entries")
    if not any(
        constraint.get("column_names") == ["reference"]
        for constraint in unique_constraints
    ):
        duplicate_reference = bind.execute(
            sa.text(
                "SELECT reference FROM journal_entries "
                "GROUP BY reference HAVING COUNT(*) > 1 LIMIT 1"
            )
        ).first()
        if duplicate_reference:
            raise RuntimeError(
                "Cannot add the unique journal reference constraint: "
                f"duplicate reference {duplicate_reference[0]!r} exists. "
                "Resolve duplicate references and rerun alembic upgrade head."
            )

        with op.batch_alter_table("journal_entries") as batch_op:
            batch_op.create_unique_constraint(
                "uq_journal_entries_reference",
                ["reference"],
            )


def downgrade() -> None:
    with op.batch_alter_table("journal_entries") as batch_op:
        batch_op.drop_constraint(
            "uq_journal_entries_reference",
            type_="unique",
        )

    # A downgrade can fail if reconciliation-only incidents have been created
    # with a NULL payment_id. Resolve or remove those rows before downgrading.
    with op.batch_alter_table("incidents") as batch_op:
        batch_op.alter_column(
            "payment_id",
            existing_type=sa.String(length=50),
            nullable=False,
        )
