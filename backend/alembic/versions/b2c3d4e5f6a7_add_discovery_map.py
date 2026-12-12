"""add discovery map zones, missions and observations

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

U = sa.Uuid(as_uuid=True)


def _ts():
    return [sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False)]


def upgrade() -> None:
    op.create_table(
        "discovery_zones",
        sa.Column("id", U, nullable=False),
        *_ts(),
        sa.Column("incident_id", U, nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("min_lat", sa.Float(), nullable=False), sa.Column("min_lon", sa.Float(), nullable=False),
        sa.Column("max_lat", sa.Float(), nullable=False), sa.Column("max_lon", sa.Float(), nullable=False),
        sa.Column("population_estimate", sa.Integer(), nullable=True),
        sa.Column("exposure", sa.String(16), nullable=True),
        sa.Column("accessibility", sa.String(16), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], name=op.f("fk_discovery_zones_incident_id_incidents"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discovery_zones")),
        sa.UniqueConstraint("code", name=op.f("uq_discovery_zones_code")),
    )
    op.create_index(op.f("ix_discovery_zones_incident_id"), "discovery_zones", ["incident_id"])
    op.create_table(
        "discovery_missions",
        sa.Column("id", U, nullable=False),
        *_ts(),
        sa.Column("zone_id", U, nullable=False), sa.Column("incident_id", U, nullable=False),
        sa.Column("organization_id", U, nullable=False), sa.Column("mission_id", U, nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("assigned_user_id", U, nullable=True), sa.Column("created_by_id", U, nullable=True),
        sa.ForeignKeyConstraint(["zone_id"], ["discovery_zones.id"], name=op.f("fk_discovery_missions_zone_id_discovery_zones"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["incident_id"], ["incidents.id"], name=op.f("fk_discovery_missions_incident_id_incidents"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name=op.f("fk_discovery_missions_organization_id_organizations"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mission_id"], ["missions.id"], name=op.f("fk_discovery_missions_mission_id_missions"), ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], name=op.f("fk_discovery_missions_assigned_user_id_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], name=op.f("fk_discovery_missions_created_by_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discovery_missions")),
        sa.UniqueConstraint("mission_id", name=op.f("uq_discovery_missions_mission_id")),
    )
    op.create_index(op.f("ix_discovery_missions_zone_id"), "discovery_missions", ["zone_id"])
    op.create_index(op.f("ix_discovery_missions_incident_id"), "discovery_missions", ["incident_id"])
    op.create_index(op.f("ix_discovery_missions_status"), "discovery_missions", ["status"])
    op.create_table(
        "discovery_observations",
        sa.Column("id", U, nullable=False),
        sa.Column("zone_id", U, nullable=False), sa.Column("mission_id", U, nullable=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lat", sa.Float(), nullable=True), sa.Column("lon", sa.Float(), nullable=True),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=True),
        sa.Column("trusted", sa.Boolean(), nullable=False),
        sa.Column("submitted_by_id", U, nullable=True),
        sa.Column("note", sa.String(500), nullable=True),
        sa.ForeignKeyConstraint(["zone_id"], ["discovery_zones.id"], name=op.f("fk_discovery_observations_zone_id_discovery_zones"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mission_id"], ["discovery_missions.id"], name=op.f("fk_discovery_observations_mission_id_discovery_missions"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["submitted_by_id"], ["users.id"], name=op.f("fk_discovery_observations_submitted_by_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discovery_observations")),
    )
    op.create_index(op.f("ix_discovery_observations_zone_id"), "discovery_observations", ["zone_id"])
    op.create_index(op.f("ix_discovery_observations_kind"), "discovery_observations", ["kind"])


def downgrade() -> None:
    op.drop_table("discovery_observations")
    op.drop_table("discovery_missions")
    op.drop_table("discovery_zones")
