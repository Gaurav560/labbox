"""Replies to customers, written by code from fixed templates. The model picks which template; it never writes the
words, so it can never promise what Sahyadri did not decide."""
import pricing

TEMPLATES = {
    "storage_quote": "Storage on {container_id} so far is Rs {amount:,} (tariff: {free} free days, then Rs {rate} per TEU per day).",
    "release_status": "Customs status of {container_id}: {customs}.",
    "handover_to_staff": "Thank you. A member of our operations team will reply to this ticket.",
}


def render(kind, container_id=""):
    """The reply text for a template kind, filled in from Sahyadri's own data. Raises ValueError for an unknown kind
    or container."""
    if kind not in TEMPLATES:
        raise ValueError(f"unknown reply kind {kind}")
    if kind == "handover_to_staff":
        return TEMPLATES[kind]
    c = pricing.container(container_id)
    if c is None:
        raise ValueError(f"unknown container {container_id}")
    return TEMPLATES[kind].format(container_id=container_id, amount=pricing.storage_charge(container_id),
                                  free=pricing.FREE_DAYS, rate=pricing.RATE_PER_TEU_DAY, customs=c["customs"])
