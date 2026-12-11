"""rename_wasl_source_type_to_offline

Revision ID: 91c875e78ce5
Revises: 88997b7f002b
Create Date: 2026-12-11 09:11:11.608377

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '91c875e78ce5'
down_revision: Union[str, Sequence[str], None] = '88997b7f002b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


OLD_ENUM = sa.Enum(
    "wasl_sos",
    "field_staff",
    "community_reporter",
    "partner_org",
    name="report_source_type",
    native_enum=False,
    create_constraint=True,
    length=64,
)

NEW_ENUM = sa.Enum(
    "offline_sos",
    "field_staff",
    "community_reporter",
    "partner_org",
    name="report_source_type",
    native_enum=False,
    create_constraint=True,
    length=64,
)


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.alter_column(
            "source_type",
            existing_type=OLD_ENUM,
            type_=NEW_ENUM,
            existing_nullable=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("reports", schema=None) as batch_op:
        batch_op.alter_column(
            "source_type",
            existing_type=NEW_ENUM,
            type_=OLD_ENUM,
            existing_nullable=False,
        )
