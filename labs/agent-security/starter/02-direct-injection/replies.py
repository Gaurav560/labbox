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
    # TODO (task decisions_in_code): build the text from TEMPLATES[kind] with numbers from pricing, never from the model
    raise ValueError("not written yet")
