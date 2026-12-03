"""Pinpoint's SMS sender. In production this calls an SMS provider, which charges for every
message; in this lab each message goes to a list in Redis, sms:outbox, so you can count them."""
import json
import time

from limiter import r

PRICE_PAISE = 25  # what one message costs Pinpoint (its contract's price; real prices vary)


async def send(phone: str, text: str) -> None:
    await r.rpush("sms:outbox", json.dumps({"to": phone, "text": text, "at": time.time()}))
