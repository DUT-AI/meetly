"""add_mcp_tokens_and_audit_logs

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-12-22 01:15:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4d5e6f7a8b9"
down_revision: str | None = "b3c4d5e6f7a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mcp_access_tokens",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("token_prefix", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index(
        "ux_mcp_access_tokens_token_hash",
        "mcp_access_tokens",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_mcp_access_tokens_user_id_created_at",
        "mcp_access_tokens",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_access_tokens_user_id"),
        "mcp_access_tokens",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "mcp_audit_logs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("token_id", sa.String(length=36), nullable=True),
        sa.Column("tool_name", sa.String(length=64), nullable=False),
        sa.Column("workspace_id", sa.String(length=36), nullable=True),
        sa.Column("project_id", sa.String(length=36), nullable=True),
        sa.Column("task_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["token_id"], ["mcp_access_tokens.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_mcp_audit_logs_user_id_created_at",
        "mcp_audit_logs",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_mcp_audit_logs_task_id",
        "mcp_audit_logs",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_audit_logs_user_id"),
        "mcp_audit_logs",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_audit_logs_token_id"),
        "mcp_audit_logs",
        ["token_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_mcp_audit_logs_created_at"),
        "mcp_audit_logs",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_mcp_audit_logs_created_at"), table_name="mcp_audit_logs")
    op.drop_index(op.f("ix_mcp_audit_logs_token_id"), table_name="mcp_audit_logs")
    op.drop_index(op.f("ix_mcp_audit_logs_user_id"), table_name="mcp_audit_logs")
    op.drop_index("ix_mcp_audit_logs_task_id", table_name="mcp_audit_logs")
    op.drop_index("ix_mcp_audit_logs_user_id_created_at", table_name="mcp_audit_logs")
    op.drop_table("mcp_audit_logs")

    op.drop_index(op.f("ix_mcp_access_tokens_user_id"), table_name="mcp_access_tokens")
    op.drop_index(
        "ix_mcp_access_tokens_user_id_created_at", table_name="mcp_access_tokens"
    )
    op.drop_index("ux_mcp_access_tokens_token_hash", table_name="mcp_access_tokens")
    op.drop_table("mcp_access_tokens")
