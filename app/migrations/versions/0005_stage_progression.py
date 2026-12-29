from alembic import op
import sqlalchemy as sa


revision = "0005_stage_progression"
down_revision = "0004_challenge_retries"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    existing_columns = {
        column["name"]
        for column in inspector.get_columns("players")
    }

    if "current_stage" not in existing_columns:
        op.add_column(
            "players",
            sa.Column(
                "current_stage",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("1"),
            ),
        )

    if "highest_stage_unlocked" not in existing_columns:
        op.add_column(
            "players",
            sa.Column(
                "highest_stage_unlocked",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("1"),
            ),
        )


def downgrade():
    inspector = sa.inspect(op.get_bind())
    existing_columns = {
        column["name"]
        for column in inspector.get_columns("players")
    }

    with op.batch_alter_table("players") as batch_op:
        if "highest_stage_unlocked" in existing_columns:
            batch_op.drop_column("highest_stage_unlocked")

        if "current_stage" in existing_columns:
            batch_op.drop_column("current_stage")
