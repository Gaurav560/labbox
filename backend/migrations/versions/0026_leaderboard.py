"""The leaderboard (owner, 6 December): the learner's name is shown only when they opt in; failed checks per task before
its first pass (the accuracy board), filled from past checks. Additive only.

Revision ID: 0026
Revises: 0025
"""
import json

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_profile", sa.Column("leaderboard_name", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("task_progress", sa.Column("failed_checks", sa.Integer(), nullable=False, server_default="0"))
    # From past checks: in each run, a failure counts only for the first failing task (the one being worked on; checks
    # list tasks in chapter order), and only before that task first passed.
    conn = op.get_bind()
    first = {(r.user_id, r.lab_id, r.task_id): r.first_passed_at for r in conn.execute(sa.text(
        "SELECT user_id, lab_id, task_id, first_passed_at FROM task_progress"))}
    counts: dict[tuple, int] = {}
    for run in conn.execute(sa.text("SELECT user_id, lab_id, results_json, created_at FROM checkrun ORDER BY id")):
        try:
            results = json.loads(run.results_json or "[]")
        except ValueError:
            continue
        failing = next((r for r in results if isinstance(r, dict) and r.get("task") and not r.get("passed")), None)
        if failing is None:
            continue
        key = (run.user_id, run.lab_id, failing["task"])
        if key not in first:
            continue
        passed_at = first[key]
        if passed_at is not None and run.created_at is not None and str(run.created_at) >= str(passed_at):
            continue
        counts[key] = counts.get(key, 0) + 1
    for (user_id, lab_id, task_id), n in counts.items():
        conn.execute(sa.text("UPDATE task_progress SET failed_checks = :n WHERE user_id = :u AND lab_id = :l AND task_id = :t"),
                     {"n": n, "u": user_id, "l": lab_id, "t": task_id})


def downgrade() -> None:
    raise NotImplementedError("Migrations are additive only; restore a backup instead of downgrading")
