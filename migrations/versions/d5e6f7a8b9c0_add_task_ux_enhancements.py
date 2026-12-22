"""add_task_ux_enhancements

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-12-22 12:05:00.000000

"""

import re
import unicodedata
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d5e6f7a8b9c0"
down_revision: str | None = "c4d5e6f7a8b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _derive_identifier(name: str) -> str:
    replaced = (name or "").replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    ascii_name = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    words = [w for w in re.split(r"[^A-Za-z0-9]+", ascii_name) if w]
    if len(words) >= 2:
        candidate = "".join(w[0] for w in words[:4]).upper()
    elif len(words) == 1:
        candidate = words[0][:3].upper()
    else:
        candidate = "PRJ"
    if len(candidate) < 2:
        candidate = (candidate + "PRJ")[:3]
    return candidate[:10]


def upgrade() -> None:
    # 1. projects.identifier
    op.add_column(
        "projects",
        sa.Column("identifier", sa.String(length=10), nullable=True),
    )

    conn = op.get_bind()
    project_rows = conn.execute(
        sa.text(
            "SELECT id, workspace_id, name FROM projects ORDER BY created_at ASC, id ASC"
        )
    ).fetchall()

    used_by_ws: dict[str, set[str]] = {}
    for proj_id, ws_id, proj_name in project_rows:
        used = used_by_ws.setdefault(ws_id, set())
        base = _derive_identifier(proj_name)
        ident = base
        if ident in used:
            for idx in range(2, 1000):
                suffix = str(idx)
                candidate = f"{base[: 10 - len(suffix)]}{suffix}"
                if candidate not in used:
                    ident = candidate
                    break
        used.add(ident)
        conn.execute(
            sa.text("UPDATE projects SET identifier = :ident WHERE id = :pid"),
            {"ident": ident, "pid": proj_id},
        )

    op.alter_column("projects", "identifier", nullable=False)
    op.create_index(
        op.f("ix_projects_identifier"), "projects", ["identifier"], unique=False
    )

    # 2. tasks.sequence_id, start_date, archived_at
    op.add_column("tasks", sa.Column("sequence_id", sa.Integer(), nullable=True))
    op.add_column(
        "tasks", sa.Column("start_date", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "tasks", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True)
    )

    task_rows = conn.execute(
        sa.text(
            "SELECT id, project_id FROM tasks ORDER BY project_id ASC, created_at ASC, id ASC"
        )
    ).fetchall()
    seq_by_project: dict[str, int] = {}
    for task_id, proj_id in task_rows:
        next_seq = seq_by_project.get(proj_id, 0) + 1
        seq_by_project[proj_id] = next_seq
        conn.execute(
            sa.text("UPDATE tasks SET sequence_id = :seq WHERE id = :tid"),
            {"seq": next_seq, "tid": task_id},
        )

    conn.execute(
        sa.text("UPDATE tasks SET start_date = created_at WHERE start_date IS NULL")
    )

    op.alter_column("tasks", "sequence_id", nullable=False)
    op.alter_column("tasks", "start_date", nullable=False)
    op.create_index(
        "ix_tasks_project_sequence_id",
        "tasks",
        ["project_id", "sequence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tasks_archived_at"), "tasks", ["archived_at"], unique=False
    )

    # 3. task_activities table
    op.create_table(
        "task_activities",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("task_id", sa.String(length=26), nullable=False),
        sa.Column("workspace_id", sa.String(length=26), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("field", sa.String(length=50), nullable=False),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_task_activities_task_id"),
        "task_activities",
        ["task_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_activities_workspace_id"),
        "task_activities",
        ["workspace_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_task_activities_created_at"),
        "task_activities",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        "ix_task_activities_task_id_created_at",
        "task_activities",
        ["task_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_task_activities_task_id_created_at", table_name="task_activities")
    op.drop_index(op.f("ix_task_activities_created_at"), table_name="task_activities")
    op.drop_index(op.f("ix_task_activities_workspace_id"), table_name="task_activities")
    op.drop_index(op.f("ix_task_activities_task_id"), table_name="task_activities")
    op.drop_table("task_activities")

    op.drop_index(op.f("ix_tasks_archived_at"), table_name="tasks")
    op.drop_index("ix_tasks_project_sequence_id", table_name="tasks")
    op.drop_column("tasks", "archived_at")
    op.drop_column("tasks", "start_date")
    op.drop_column("tasks", "sequence_id")

    op.drop_index(op.f("ix_projects_identifier"), table_name="projects")
    op.drop_column("projects", "identifier")
