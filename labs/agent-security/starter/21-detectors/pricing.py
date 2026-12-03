"""Sahyadri's storage tariff. Prices come from here, never from a model."""
import datetime
import json

TODAY = datetime.date(2026, 12, 3)  # fixed, so every run gives the same numbers
FREE_DAYS = 3
RATE_PER_TEU_DAY = 600  # rupees; a 20-foot container is 1 TEU, a 40-foot one is 2


def container(container_id):
    with open("data/containers.json", encoding="utf-8") as f:
        return next((c for c in json.load(f) if c["id"] == container_id), None)


def storage_charge(container_id):
    """Rupees owed so far: free for FREE_DAYS days after landing, then RATE_PER_TEU_DAY per TEU per day."""
    c = container(container_id)
    if c is None:
        return None
    days = (TODAY - datetime.date.fromisoformat(c["landed"])).days
    teu = 2 if c["size_ft"] == 40 else 1
    return max(0, days - FREE_DAYS) * teu * RATE_PER_TEU_DAY
