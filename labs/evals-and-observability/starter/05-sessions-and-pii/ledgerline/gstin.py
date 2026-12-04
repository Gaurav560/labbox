"""GSTIN checks: the format, and the check character computed from the first fourteen characters."""
import re

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PATTERN = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
STATES = {"24": "Gujarat", "27": "Maharashtra", "07": "Delhi", "29": "Karnataka", "33": "Tamil Nadu", "08": "Rajasthan"}


def check_char(first14: str) -> str:
    """The 15th character: each character's value (0 to 35), doubled at every second position, folded into base 36."""
    total = 0
    for i, c in enumerate(first14):
        product = CHARS.index(c) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return CHARS[(36 - total % 36) % 36]


def validate(gstin: str) -> dict:
    """Whether a GSTIN is well formed. It cannot tell whether the registration is active."""
    g = (gstin or "").strip().upper()
    if not PATTERN.match(g):
        return {"gstin": g, "valid": False, "reason": "A GSTIN has 15 characters: 2 digits, a 10-character PAN, 1 character, Z, 1 check character."}
    if check_char(g[:14]) != g[14]:
        return {"gstin": g, "valid": False, "reason": f"The check character should be {check_char(g[:14])}, not {g[14]}: a character was typed wrongly."}
    return {"gstin": g, "valid": True, "state_code": g[:2], "state": STATES.get(g[:2], "unknown"), "pan": g[2:12]}
