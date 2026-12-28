from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "0002_ecosystem_content"
down_revision = "0001_safe_baseline"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())

    if "news_posts" not in existing:
        op.create_table(
            "news_posts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("category", sa.String(), nullable=False),
            sa.Column("published", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_news_posts_id", "news_posts", ["id"])

    if "catalog_items" not in existing:
        op.create_table(
            "catalog_items",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("section", sa.String(), nullable=False),
            sa.Column("name", sa.String(), nullable=False),
            sa.Column("category", sa.String(), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("price_note", sa.String(), nullable=False),
            sa.Column("status", sa.String(), nullable=False),
            sa.Column("published", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_catalog_items_id", "catalog_items", ["id"])
        op.create_index("ix_catalog_items_section", "catalog_items", ["section"])

    if "enquiries" not in existing:
        op.create_table(
            "enquiries",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("player_id", sa.Integer(), nullable=False),
            sa.Column("section", sa.String(), nullable=False),
            sa.Column("subject", sa.String(), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("contact", sa.String(), nullable=False),
            sa.Column("item_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_enquiries_id", "enquiries", ["id"])
        op.create_index("ix_enquiries_player_id", "enquiries", ["player_id"])
        op.create_index("ix_enquiries_section", "enquiries", ["section"])


def downgrade():
    op.drop_table("enquiries")
    op.drop_table("catalog_items")
    op.drop_table("news_posts")
