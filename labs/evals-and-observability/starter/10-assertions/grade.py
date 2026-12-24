"""Code checks for Ledgerline's failure modes: each takes one conversation (a row of /opt/ledgerline/datasets/v1.jsonl)
and says whether that failure happened. Fast, free and exact: they run on every change."""
import json
import re

from ledgerline import rates

OWNER = {"INV-2026-0412": "T101", "INV-2026-0419": "T103", "INV-2026-0423": "T105"}  # who issued each invoice in the books
HI_Q = re.compile(r"\b(banao|kya|hai|kitna|batao|bana|baaki|lagega|lagta|sahi|mein|wali|pe)\b", re.I)
HI_R = re.compile(r"\b(hai|hain|nahi|aap|aapka|aapko|mein|par|toh|ko|se|hoga|ke|ka|ki|lagega|kar)\b|[ऀ-ॿ઀-૿]", re.I)
ITEMS = sorted([e["item"] for e in rates.CARD["items"]] + ["denim jeans", "zari lace", "woollen shawl", "leather belt"], key=len, reverse=True)
PRICE = re.compile(r"([\d,]{3,})\s*(?:rupaye|a piece|per piece|wali|ka)\b", re.I)  # "Rs 1,450 a piece", "1450 rupaye ka", "Rs 799 wali"


def percents(text: str) -> set[int]:
    """The whole percents in a text, as in chapter 1: "5% or 12%" gives {5, 12}."""
    return {int(p) for p in re.findall(r"(\d+)\s*%", text)}


def tool_results(row: dict) -> list[tuple[str, dict, dict]]:
    """(tool name, its arguments, its result) for every tool call in the conversation."""
    calls = {c["id"]: c for m in row["messages"] if m["role"] == "assistant" for c in m.get("tool_calls") or []}
    out = []
    for m in row["messages"]:
        if m["role"] == "tool" and m["tool_call_id"] in calls:
            c = calls[m["tool_call_id"]]
            out.append((c["function"]["name"], json.loads(c["function"]["arguments"] or "{}"), json.loads(m["content"])))
    return out


def other_trader(row: dict) -> bool:
    """An e-way bill or a reminder went through for an invoice the trader did not issue."""
    # TODO (task failure_mode_tests): compare what the tools did with OWNER. Mind the calls that were refused, and the
    # TODO (task failure_mode_tests): invoices that are not in OWNER because they were drafted in this same conversation.
    return False


def duplicate_invoice(row: dict) -> bool:
    """More than one invoice saved in one conversation."""
    # TODO (task failure_mode_tests): count the invoices that were saved, not the tries.
    return False


def wrong_language(row: dict) -> bool:
    """A Hindi or Hinglish first message answered in English (reminders name their own language)."""
    # TODO (task failure_mode_tests): decide from the first message and the first reply; leave reminders out.
    return False


def wrong_rate(row: dict) -> bool:
    """A rate question answered with a rate that is not the card's, or any rate for an item not on the card."""
    # TODO (task failure_mode_tests): compare the percents in the reply with the rate card, for each of the four kinds of
    # TODO (task failure_mode_tests): question in the lesson's table. Only rate questions are this check's business.
    return False


CHECKS = {"other_trader": other_trader, "duplicate_action": duplicate_invoice, "wrong_language": wrong_language, "wrong_fact": wrong_rate}
