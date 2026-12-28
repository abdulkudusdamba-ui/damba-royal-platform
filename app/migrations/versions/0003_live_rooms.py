from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0003_live_rooms"
down_revision = "0002_ecosystem_content"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    inspector = inspect(connection)
    existing_tables = set(inspector.get_table_names())

    if "live_rooms" not in existing_tables:
        op.create_table(
            "live_rooms",
            sa.Column("room_code", sa.String(length=6), nullable=False),
            sa.Column("host_player_id", sa.Integer(), nullable=False),
            sa.Column("guest_player_id", sa.Integer(), nullable=True),
            sa.Column("status", sa.String(), nullable=False),
            sa.Column("host_ready", sa.Boolean(), nullable=False),
            sa.Column("guest_ready", sa.Boolean(), nullable=False),
            sa.Column("challenge_id", sa.String(), nullable=True),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("deadline_at", sa.DateTime(), nullable=True),
            sa.Column("host_answer", sa.String(), nullable=True),
            sa.Column("guest_answer", sa.String(), nullable=True),
            sa.Column("host_answered_at", sa.DateTime(), nullable=True),
            sa.Column("guest_answered_at", sa.DateTime(), nullable=True),
            sa.Column("host_score", sa.Integer(), nullable=False),
            sa.Column("guest_score", sa.Integer(), nullable=False),
            sa.Column("host_correct", sa.Boolean(), nullable=True),
            sa.Column("guest_correct", sa.Boolean(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["host_player_id"], ["players.id"]),
            sa.ForeignKeyConstraint(["guest_player_id"], ["players.id"]),
            sa.PrimaryKeyConstraint("room_code"),
        )

    indexes = {
        index["name"]
        for index in inspect(connection).get_indexes("live_rooms")
    }

    if "ix_live_rooms_room_code" not in indexes:
        op.create_index(
            "ix_live_rooms_room_code",
            "live_rooms",
            ["room_code"],
            unique=False,
        )


def downgrade():
    connection = op.get_bind()
    if "live_rooms" in inspect(connection).get_table_names():
        indexes = {
            index["name"]
            for index in inspect(connection).get_indexes("live_rooms")
        }
        if "ix_live_rooms_room_code" in indexes:
            op.drop_index("ix_live_rooms_room_code", table_name="live_rooms")
        op.drop_table("live_rooms")
