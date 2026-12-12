"""add mesh packets and acks

Revision ID: a1b2c3d4e5f6
Revises: 9713fc913dd9
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "9713fc913dd9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mesh_packets",
        sa.Column("msg_id", sa.LargeBinary(16), nullable=False),
        sa.Column("content_hash", sa.LargeBinary(32), nullable=False),
        sa.Column("sender_pk", sa.LargeBinary(32), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("plaintext", sa.Text(), nullable=False),
        sa.Column("state", sa.Integer(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("msg_id", name=op.f("pk_mesh_packets")),
    )
    op.create_index(op.f("ix_mesh_packets_sender_pk"), "mesh_packets", ["sender_pk"])
    op.create_table(
        "mesh_acks",
        sa.Column("seq", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), autoincrement=True, nullable=False),
        sa.Column("msg_id", sa.LargeBinary(16), nullable=False),
        sa.Column("state", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw", sa.LargeBinary(98), nullable=False),
        sa.PrimaryKeyConstraint("seq", name=op.f("pk_mesh_acks")),
    )
    op.create_index(op.f("ix_mesh_acks_msg_id"), "mesh_acks", ["msg_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_mesh_acks_msg_id"), table_name="mesh_acks")
    op.drop_table("mesh_acks")
    op.drop_index(op.f("ix_mesh_packets_sender_pk"), table_name="mesh_packets")
    op.drop_table("mesh_packets")
