"""Lostdesk with one route more: the money in a wallet is counted twice, by two people, and a log says who did what.
Run it: fastapi dev try_wallet.py --host 0.0.0.0 --port 8000"""
import logging

from fastapi import HTTPException

from main import CurrentUser, app  # your own Lostdesk, with its sign-in

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lostdesk")

WALLETS = {1: {"id": 1, "title": "brown wallet", "rupees": 1840, "counted_by": "meera", "confirmed_by": None}}


@app.post("/wallets/{wallet_id}/confirm")
def confirm_count(wallet_id: int, user: CurrentUser):
    if wallet_id not in WALLETS:
        raise HTTPException(status_code=404, detail="No wallet with that id")
    wallet = WALLETS[wallet_id]
    if wallet["counted_by"] == user["username"]:
        log.warning("%s was refused: nobody confirms their own count of wallet %s", user["username"], wallet_id)
        raise HTTPException(status_code=403, detail="Somebody else has to count this wallet again")
    wallet["confirmed_by"] = user["username"]
    log.info("%s confirmed wallet %s, %r", user["username"], wallet_id, wallet["title"])
    return wallet
