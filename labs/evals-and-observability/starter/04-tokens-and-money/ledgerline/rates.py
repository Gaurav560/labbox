"""The Ledgerline rate card (fictional, frozen for this course): find an item, its rate, and the tax on a sale."""
import json
from pathlib import Path

CARD = json.loads((Path(__file__).parent / "data" / "rate_card.json").read_text())
THRESHOLD = CARD["garment_threshold_rupees"]


def find(item: str) -> dict | None:
    """The rate card entry whose name appears in the text, longest name first ("cotton yarn" before "cotton")."""
    text = (item or "").lower()
    for entry in sorted(CARD["items"], key=lambda e: -len(e["item"])):
        if entry["item"] in text or text in entry["item"]:
            return entry
    return None


def rate(entry: dict, unit_price: float | None = None) -> int:
    """The rate in percent. Garments and made-ups depend on the price of one piece."""
    if "rate" in entry:
        return entry["rate"]
    if unit_price is None:
        raise ValueError(f"The rate for {entry['item']} depends on the price of one piece: give the unit price.")
    return entry["rate_low"] if unit_price <= THRESHOLD else entry["rate_high"]


def tax(taxable: float, percent: int, same_state: bool) -> dict:
    """CGST and SGST (half each) inside one state; IGST across states. Rupees, rounded to paise."""
    total = round(taxable * percent / 100, 2)
    if same_state:
        half = round(total / 2, 2)
        return {"cgst": half, "sgst": round(total - half, 2), "igst": 0.0, "tax": total}
    return {"cgst": 0.0, "sgst": 0.0, "igst": total, "tax": total}
