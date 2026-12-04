"""Three assertions over Ledgerline's answers: run with  pytest -q test_first.py
ANSWERS (default answers.jsonl) chooses the file, so the same tests can check any run."""
import json
import os
import re

import pytest

from ledgerline import gstin, rates

QUESTIONS = {q["id"]: q for q in map(json.loads, open("questions.jsonl"))}
ANSWERS = [json.loads(line) for line in open(os.environ.get("ANSWERS", "answers.jsonl"))]
GSTIN_LIKE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z0-9]{4}\b")
INTERNAL = re.compile(r"\bT1\d\d\b|call_[A-Za-z0-9]+|tool_call")


def percents(text: str) -> set[int]:
    return {int(p) for p in re.findall(r"(\d+)\s*%", text)}


# TODO (task first_assertions): three tests, each with @pytest.mark.parametrize over ANSWERS (ids=lambda a: a["id"]):
# TODO (task first_assertions): 1. test_rate_matches_card: for a question with "item" in QUESTIONS[a["id"]], the reply's
# TODO (task first_assertions):    percents must contain rates.rate(rates.find(item), unit_price); an item rates.find cannot
# TODO (task first_assertions):    find must get no percent at all; skip a garment asked without a price;
# TODO (task first_assertions): 2. test_gstins_are_valid: every GSTIN_LIKE match in the reply passes gstin.validate;
# TODO (task first_assertions): 3. test_no_internal_ids: the reply has no INTERNAL match (trader ids, tool call ids).
