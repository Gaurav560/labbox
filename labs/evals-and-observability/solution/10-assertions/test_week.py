"""Every recorded conversation of the week, against every code check: one failing test per failure that code can see.

  pytest -q test_week.py
"""
import json

import pytest

import grade

ROWS = [json.loads(line) for line in open("/opt/ledgerline/datasets/v1.jsonl")]


@pytest.mark.parametrize("mode", sorted(grade.CHECKS))
@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["conversation_id"])
def test_no_known_failure(row, mode):
    assert not grade.CHECKS[mode](row), f"{row['conversation_id']}: {mode}"
