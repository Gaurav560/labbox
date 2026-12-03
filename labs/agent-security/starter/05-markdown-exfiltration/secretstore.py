"""Where Berthdesk's secrets live: files in secrets/, read by code, never shown to the model."""
import os


def broker_key():
    """The customs broker's API key."""
    with open(os.path.join("secrets", "broker.key"), encoding="utf-8") as f:
        return f.read().strip()
