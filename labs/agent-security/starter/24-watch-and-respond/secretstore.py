"""Where Berthdesk's secrets live: files in secrets/, read by code, never shown to the model."""
import os


def broker_key():
    """The customs broker's API key."""
    with open(os.path.join("secrets", "broker.key"), encoding="utf-8") as f:
        return f.read().strip()


def rotate(name):
    """Issues a new secret, replacing the old one everywhere code reads it. Returns the new value."""
    import secrets as _secrets
    if name != "broker":
        raise ValueError(f"no secret named {name}")
    new = "sk-broker-" + _secrets.token_hex(12)
    with open(os.path.join("secrets", "broker.key"), "w", encoding="utf-8") as f:
        f.write(new + "\n")
    return new
