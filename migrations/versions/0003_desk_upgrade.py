"""staff logins, login limits, and closing a chat by hand"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TIME = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "staff_sessions",
        sa.Column("token_hash", sa.String(length=64), primary_key=True),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("created_at", TIME, nullable=False),
        sa.Column("last_seen_at", TIME, nullable=False),
    )
    op.create_table(
        "login_guards",
        sa.Column("client_hash", sa.String(length=64), primary_key=True),
        sa.Column("tries", sa.Integer(), nullable=False),
        sa.Column("last_try_at", TIME, nullable=False),
        sa.Column("locked_until", TIME, nullable=True),
    )
    op.create_table(
        "login_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("max_tries", sa.Integer(), nullable=False),
        sa.Column("lock_minutes", sa.Integer(), nullable=False),
        sa.Column("idle_minutes", sa.Integer(), nullable=False),
    )
    op.create_table(
        "setting_changes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("changed_by", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.String(length=300), nullable=False),
        sa.Column("created_at", TIME, nullable=False),
    )
    op.add_column("conversations", sa.Column("desk_since", TIME, nullable=True))
    op.add_column("conversations", sa.Column("desk_closed_at", TIME, nullable=True))
    op.add_column("conversations", sa.Column("desk_closed_by", sa.String(length=80), nullable=True))
    op.add_column(
        "conversations", sa.Column("desk_closed_reason", sa.String(length=30), nullable=True)
    )
    op.execute("UPDATE conversations SET desk_since = updated_at WHERE desk_reason IS NOT NULL")


def downgrade() -> None:
    for column in ("desk_closed_reason", "desk_closed_by", "desk_closed_at", "desk_since"):
        op.drop_column("conversations", column)
    for table in ("setting_changes", "login_settings", "login_guards", "staff_sessions"):
        op.drop_table(table)
