from alembic import op
import sqlalchemy as sa


revision = "0004_challenge_retries"
down_revision = "0003_live_rooms"
branch_labels = None
depends_on = None


def upgrade():
    # Allow multiple attempts for the same player and mission.
    # Legacy databases may already lack this constraint because their
    # tables were created from the current SQLAlchemy model.
    inspector = sa.inspect(op.get_bind())
    existing_constraints = {
        constraint.get("name")
        for constraint in inspector.get_unique_constraints(
            "challenge_attempts"
        )
    }

    if "uq_player_challenge" in existing_constraints:
        with op.batch_alter_table("challenge_attempts") as batch_op:
            batch_op.drop_constraint(
                "uq_player_challenge",
                type_="unique",
            )

    # A successful completion is unique, even though failed attempts
    # may now be recorded repeatedly.
    op.create_table(
        "challenge_completions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("player_id", sa.Integer(), nullable=False),
        sa.Column("challenge_id", sa.String(), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "player_id",
            "challenge_id",
            name="uq_player_challenge_completion",
        ),
    )
    op.create_index(
        "ix_challenge_completions_id",
        "challenge_completions",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_challenge_completions_player_id",
        "challenge_completions",
        ["player_id"],
        unique=False,
    )
    op.create_index(
        "ix_challenge_completions_challenge_id",
        "challenge_completions",
        ["challenge_id"],
        unique=False,
    )

    # Preserve successful progress earned before this migration.
    op.execute(
        sa.text("""
            INSERT INTO challenge_completions
                (player_id, challenge_id, completed_at)
            SELECT player_id, challenge_id, MIN(completed_at)
            FROM challenge_attempts
            WHERE correct = 1
            GROUP BY player_id, challenge_id
        """)
    )


def downgrade():
    # Do not restore the old one-attempt restriction: doing so could
    # fail or destroy retry history created after this migration.
    op.drop_index(
        "ix_challenge_completions_challenge_id",
        table_name="challenge_completions",
    )
    op.drop_index(
        "ix_challenge_completions_player_id",
        table_name="challenge_completions",
    )
    op.drop_index(
        "ix_challenge_completions_id",
        table_name="challenge_completions",
    )
    op.drop_table("challenge_completions")
