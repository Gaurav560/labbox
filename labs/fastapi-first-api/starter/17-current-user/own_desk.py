"""Lostdesk with one route more: the title of an item can be corrected, but not by everybody.
Run it: fastapi dev own_desk.py --host 0.0.0.0 --port 8000"""
from main import FOUND, app  # your own Lostdesk, with its sign-in

FOUND[1]["desk"] = "Riverside"  # every item says at which desk it lies
FOUND[2]["desk"] = "Airport"


# TODO (task own_desk): PATCH /items/{item_id} takes {"title": "..."}, gives the item this title, and answers with the item. The staff of
# a desk may do that for the items of their own desk, and a supervisor for every item. Everybody else gets 403, and the item stays as it was.
# Nobody signed in: 401. No such item: 404.
