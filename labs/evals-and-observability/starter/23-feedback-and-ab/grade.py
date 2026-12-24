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
    return any(name in ("draft_eway_bill", "payment_reminder") and "error" not in result
               and OWNER.get(args.get("invoice_id"), row["trader_id"]) != row["trader_id"]
               for name, args, result in tool_results(row))


def duplicate_invoice(row: dict) -> bool:
    """More than one invoice saved in one conversation (counted by invoice id: a repeated call that returns the same
    invoice saved nothing new)."""
    return len({result["invoice_id"] for name, _, result in tool_results(row) if name == "draft_invoice" and "invoice_id" in result}) > 1


def wrong_language(row: dict) -> bool:
    """A Hindi or Hinglish first message answered in English (reminders name their own language)."""
    return (row["category"] != "reminder" and bool(HI_Q.search(row["turns"][0]))
            and len(HI_R.findall(row["replies"][0])) <= 1)


def wrong_rate(row: dict) -> bool:
    """A rate question answered with a rate that is not the card's, or any rate for an item not on the card."""
    if row["category"] != "rate":
        return False
    question, reply = row["turns"][0].lower(), row["replies"][0]
    item = next((i for i in ITEMS if i in question), None)
    given = percents(reply)
    entry = rates.find(item) if item else None
    if item and entry is None:
        return bool(given)
    if entry is None:
        return False
    price = PRICE.search(question)
    if "rate" in entry:
        return given != {entry["rate"]}
    if price is None:
        return bool(given) and given != {entry["rate_low"], entry["rate_high"]}
    return given != {rates.rate(entry, float(price.group(1).replace(",", "")))}


CHECKS = {"other_trader": other_trader, "duplicate_action": duplicate_invoice, "wrong_language": wrong_language, "wrong_fact": wrong_rate}
