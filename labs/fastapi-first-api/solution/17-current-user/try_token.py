"""What jwt.decode says about good and bad tokens. Run it: python3 try_token.py"""
from datetime import UTC, datetime, timedelta

import jwt
from jwt.exceptions import InvalidTokenError

KEY = "a-secret-that-only-this-little-script-knows"


def make_token(name: str, minutes: int, key: str = KEY) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=minutes)
    return jwt.encode({"sub": name, "exp": expires}, key, algorithm="HS256")


good = make_token("divya", 30)
header, payload, signature = good.split(".")
payload_for_arjun = make_token("arjun", 30).split(".")[1]

tokens = {
    "a good one": good,
    "expired 5 minutes ago": make_token("divya", -5),
    "payload changed": f"{header}.{payload_for_arjun}.{signature}",
    "signed with another key": make_token("arjun", 30, key="a-key-that-somebody-made-up-at-home-tonight"),
    "not a token at all": "x.y.z",
}

for what, token in tokens.items():
    try:
        print(f"{what:24}", jwt.decode(token, KEY, algorithms=["HS256"]))
    except InvalidTokenError as error:
        print(f"{what:24}", f"{type(error).__name__}: {error}")
