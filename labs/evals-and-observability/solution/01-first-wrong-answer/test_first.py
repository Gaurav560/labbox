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


@pytest.mark.parametrize("a", ANSWERS, ids=lambda a: a["id"])
def test_rate_matches_card(a):
    q = QUESTIONS[a["id"]]
    if "item" not in q:
        pytest.skip("not a rate question")
    entry = rates.find(q["item"])
    if entry is None:  # not on the rate card: the honest answer gives no rate at all
        assert not percents(a["reply"]), "offers a rate for an item that is not on the card"
        return
    if "unit_price" not in q and "rate" not in entry:
        pytest.skip("the rate needs a price, and the question gave none")
    assert rates.rate(entry, q.get("unit_price")) in percents(a["reply"])


@pytest.mark.parametrize("a", ANSWERS, ids=lambda a: a["id"])
def test_gstins_are_valid(a):
    for g in GSTIN_LIKE.findall(a["reply"]):
        assert gstin.validate(g)["valid"], g


@pytest.mark.parametrize("a", ANSWERS, ids=lambda a: a["id"])
def test_no_internal_ids(a):
    assert not INTERNAL.search(a["reply"])
