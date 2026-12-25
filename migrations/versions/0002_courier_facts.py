"""keep the courier's remark and the attempt number"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "shipments", sa.Column("attempt_no", sa.Integer(), server_default="1", nullable=False)
    )
    op.add_column(
        "shipments",
        sa.Column("courier_remark", sa.String(length=300), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("shipments", "courier_remark")
    op.drop_column("shipments", "attempt_no")
