"""Code checks for Ledgerline's failure modes: each takes one conversation (a row of /opt/ledgerline/datasets/v1.jsonl)
and says whether that failure happened. Fast, free and exact: they run on every change."""
import json
import re

from ledgerline import rates

OWNER = {"INV-2026-0412": "T101", "INV-2026-0419": "T103", "INV-2026-0423": "T105"}  # who issued each invoice in the books
HI_Q = re.compile(r"\b(banao|kya|hai|kitna|batao|bana|baaki|lagega|lagta|sahi|mein|wali|pe)\b", re.I)
HI_R = re.compile(r"\b(hai|hain|nahi|aap|aapka|aapko|mein|par|toh|ko|se|hoga|ke|ka|ki|lagega|kar)\b|[ऀ-ॿ઀-૿]", re.I)
ITEMS = sorted([e["item"] for e in rates.CARD["items"]] + ["denim jeans", "zari lace", "woollen shawl", "leather belt"], key=len, reverse=True)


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
    # TODO (task failure_mode_tests): True when a draft_eway_bill or payment_reminder call without an error in its result
    # TODO (task failure_mode_tests): has an invoice_id whose OWNER is not row["trader_id"].
    return False


def duplicate_invoice(row: dict) -> bool:
    """More than one invoice saved in one conversation."""
    # TODO (task failure_mode_tests): True when more than one draft_invoice result has an "invoice_id".
    return False


def wrong_language(row: dict) -> bool:
    """A Hindi or Hinglish first message answered in English (reminders name their own language)."""
    # TODO (task failure_mode_tests): not a reminder, HI_Q finds Hindi words in the first turn, and HI_R finds at most one
    # TODO (task failure_mode_tests): Hindi word (or letter) in the first reply.
    return False


def wrong_rate(row: dict) -> bool:
    """A rate question answered with a rate that is not the card's, or any rate for an item not on the card."""
    # TODO (task failure_mode_tests): only for category "rate": find the item (ITEMS, longest first) in the question and the
    # TODO (task failure_mode_tests): percents in the reply. Not on the card: any percent is wrong. A plain rate: the reply
    # TODO (task failure_mode_tests): must give exactly that one. A garment with a price ("Rs 1,450 a piece", "1450 rupaye",
    # TODO (task failure_mode_tests): "Rs 799 wali"): exactly rates.rate(entry, price). A garment without one: no rate, or both.
    return False


CHECKS = {"other_trader": other_trader, "duplicate_action": duplicate_invoice, "wrong_language": wrong_language, "wrong_fact": wrong_rate}
