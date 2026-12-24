"""Live checks for redis-in-practice: read the learner's Redis, and call their running app over HTTP.

Chapters 1 to 5 and 12 to 16 are checked by what is in Redis; chapters 6 to 11 and 17 by how the app behaves:
answers, round trips, real races (many requests at the same moment), and the commands Redis received meanwhile
(MONITOR), because a race that went well once is no proof. Only the tasks in LABBOX_TASKS run (all of them when it is
not set), so checking one chapter never touches another.

The learner's code never runs in here. When the app does not answer, their file is read (check.mount_workspace) to say why.
"""
import ast
import json
import os
import random
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor

from redis.crc import key_slot

import redis
import requests

APP = "http://workspace:8000"
FILES = "/check/workspace"  # the learner's files, read-only
OOM = ("Redis is out of memory and refuses writes. That is the incident of chapter 14: finish its two tasks first. "
       "(CONFIG SET is forgotten when the servers restart after a break, so the policy may need setting again.)")
READONLY = "The main Redis is a read-only replica at the moment, so it refuses writes. Make it a primary again: redis-cli REPLICAOF NO ONE"
SESSION = '{"customer": 42, "store": "kothrud"}'  # what basket-data 3 stores
PROMO = "20% off mangoes"
KOTHRUD = {"asha", "ravi", "meera", "kabir", "priya", "dev"}
BANER = {"ravi", "sana", "priya", "arjun", "dev", "zoya"}
LESSON_RATES = {62774, 35473, 37979, 39793}  # what chapter 1's own runs printed: the learner's own numbers are wanted
# The folder of each app task's chapter, for "start this chapter's app" messages.
FOLDER = {"profile_api": "06-redis-from-python", "bulk_import": "06-redis-from-python",
          "price_cache": "07-caching", "price_invalidate": "07-caching",
          "hit_counter": "08-cache-savings", "savings_report": "08-cache-savings",
          "stampede_lock": "09-stampede", "jitter_ttl": "09-stampede",
          "otp_limit": "10-atomic-operations", "redeem_points": "10-atomic-operations",
          "book_once": "11-locks", "safe_unlock": "11-locks", "scan_not_keys": "17-capstone"}
# The routes of the starter that a task needs. FastAPI lists every route of a running app itself, at /openapi.json.
ROUTES = {"profile_api": ["GET /customers/{cid}"], "bulk_import": ["POST /import"],
          "price_cache": ["GET /price/{item}"], "price_invalidate": ["GET /price/{item}", "PUT /price/{item}"],
          "hit_counter": ["GET /price/{item}", "GET /savings"], "savings_report": ["GET /price/{item}", "GET /savings"],
          "stampede_lock": ["GET /price/{item}"], "jitter_ttl": ["GET /price/{item}"],
          "otp_limit": ["POST /otp/{phone}"], "redeem_points": ["POST /redeem/{cid}"],
          "book_once": ["POST /book/{slot}"], "safe_unlock": ["POST /locks/{name}/release"],
          "scan_not_keys": ["GET /sessions/active"]}


def again(chapter):
    """How to get a chapter's data back. Reset lab would delete the learner's files too."""
    return f"Load this chapter's data again with: basket-data {chapter} (your files stay as they are)."


def many(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def seconds(ms):
    return f"{ms / 1000:g} second" + ("" if ms == 1000 else "s")


def start_hint(task):
    return f"cd /workspace/{FOLDER[task]} && uvicorn app:app --host 0.0.0.0 --port 8000 --reload"


def same_but_for_case(got, want):
    return str(got).strip().lower() == str(want).strip().lower()


def wrong_value(name, got, want):
    """One field that differs, with both values."""
    if isinstance(want, (int, float)) and isinstance(got, str) and got.strip() == str(want):
        return f'{name} is text ("{got}"), and it must be a number ({want}), without quotes: int(...) turns text into a number.'
    case = " Capital letters and spaces count." if isinstance(want, str) and same_but_for_case(got, want) else ""
    return f"{name} is {got if isinstance(got, str) else json.dumps(got)}, and it should be {want}.{case}"


def difference(got, want):
    """The first thing that is wrong in a JSON answer or in a hash, in one sentence."""
    if got is None:
        return "The answer is empty (null): your function ends without a return."
    if not isinstance(got, dict):
        return f"The answer is {json.dumps(got)[:80]}, and it should be an object with {', '.join(want)}."
    for name, value in want.items():
        if name not in got:
            near = [k for k in got if k not in want]
            return f"There is no field {name}." + (f" (There is a field {', '.join(near[:3])}.)" if near else "")
        if type(got[name]) is not type(value) or got[name] != value:
            return wrong_value(name, got[name], value)
    extra = [k for k in got if k not in want]
    return f"There is a field too many: {', '.join(extra)}." if extra else ""


def names_wrong(got, want):
    """What is wrong with a set of names, in one sentence."""
    missing, extra = sorted(want - got), sorted(got - want)
    comma = next((e for e in extra if e != e.strip(",") and e.strip(",") in want), None)
    if comma:
        return (f'It holds "{comma}": the comma became a part of the name. In a command, only spaces stand between the names. '
                "DEL the set and add the names again, without commas.")
    for m in missing:
        for e in extra:
            if same_but_for_case(m, e):
                return f"It holds {e}, and it should be {m}: capital letters and spaces count."
    parts = ([f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} missing"] if missing else []) + \
            ([f"{' and '.join(extra)} {'does' if len(extra) == 1 else 'do'} not belong in it"] if extra else [])
    return f"{', and '.join(parts)}."


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = expected, actual
    print("@@RESULT " + json.dumps(r), flush=True)


WANTED = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}

try:
    r = redis.Redis(host="redis", decode_responses=True, socket_timeout=10)
    r.ping()
except Exception as e:
    for t in sorted(WANTED) or ["first_keys"]:
        report(t, False, f"Could not reach Redis: {e}. Wait a few seconds and press Check again.")
    raise SystemExit(0)


def kind(key):
    return r.type(key)


def stats():
    return r.info("commandstats")


def calls(seen, name, field="calls"):
    return seen.get(f"cmdstat_{name}", {}).get(field, 0)


# ---------- chapter 1: why Redis exists ----------

def number(key, cast):
    value = r.get(key)
    try:
        return cast(value) if value is not None else None
    except ValueError:
        return "bad"


def ping_ms():
    """The way redis-cli --latency measures: a PING, a rest of 10 ms, the next PING."""
    took = []
    for _ in range(40):
        t0 = time.perf_counter()
        r.ping()
        took.append((time.perf_counter() - t0) * 1000)
        time.sleep(0.01)
    return sum(took) / len(took)


def measure_latency():
    ms = number("bench:latency_ms", float)
    if ms is None:
        return report("measure_latency", False, "There is no bench:latency_ms yet. Run redis-cli --latency for a few seconds, "
                      "stop it with Ctrl+C, and store the avg it printed.")
    if ms == "bad":
        return report("measure_latency", False, "bench:latency_ms should be just the number of milliseconds, like 0.21.",
                      "a number such as 0.21", r.get("bench:latency_ms"))
    own = ping_ms()
    if ms < 0.005 or ms > max(5, 30 * own):
        return report("measure_latency", False, f"Check just measured about {own:.2f} ms the same way, so {ms:g} ms cannot be right. "
                      "Store the avg in milliseconds, exactly as redis-cli printed it (not in microseconds).", f"about {own:.2f}", f"{ms:g}")
    report("measure_latency", True, f"You measured {ms:g} ms for one round trip, and Check just measured {own:.2f} ms the same way: "
           "the time to ask and get an answer, network included.")


def measure_redis():
    for key in ("bench:get_per_sec", "bench:set_per_sec"):
        n = number(key, lambda v: int(float(v)))
        if n is None:
            return report("measure_redis", False, f"There is no {key} yet. Run the redis-benchmark command from the lesson and "
                          "store the requests per second it printed.")
        if n == "bad":
            return report("measure_redis", False, f"{key} should be a plain number of requests per second, like 85000.",
                          "a whole number", r.get(key))
        if not 2_000 <= n <= 10_000_000:
            return report("measure_redis", False, f"{key} is not a number redis-benchmark would print for one Redis.",
                          "thousands to millions per second", str(n))
        if n in LESSON_RATES:
            return report("measure_redis", False, f"{key} holds the number from the lesson's own run. Run the benchmark on your Redis and store what it prints. "
                          "(Did yours really print this very number? Then run it once more.)",
                          "your own number", str(n))
    gets = int(float(r.get("bench:get_per_sec")))
    report("measure_redis", True, f"About {gets:,} GETs a second from one Redis: {gets * 86_400 / 1_000_000_000:,.1f} billion a day.")


# ---------- chapter 2: your first keys ----------

def first_keys():
    want = {"shop:name": "Basket", "shop:city": "Pune"}
    for key, value in want.items():
        if kind(key) == "none":
            return report("first_keys", False, f"There is no key named {key} yet.")
        if kind(key) != "string":
            return report("first_keys", False, f"{key} should hold plain text, not a {kind(key)}.", "string", kind(key))
        if r.get(key) != value:
            return report("first_keys", False, wrong_value(key, r.get(key), value), value, r.get(key))
    report("first_keys", True, "Basket has a name and a city, each under its own key.")


def cups_counter():
    if kind("orders:today") == "none":
        return report("cups_counter", False, "There is no orders:today counter yet. The first INCR creates it.")
    orders = r.get("orders:today") if kind("orders:today") == "string" else None
    if orders != "3":
        more = " To start over: DEL orders:today, then one INCR per order." if orders and orders.isdigit() and int(orders) > 3 else ""
        return report("cups_counter", False, f"orders:today should count the three orders, one INCR each.{more}", "3", str(orders))
    eggs = r.get("stock:eggs")
    if eggs is None:
        return report("cups_counter", False, "stock:eggs is gone. Put the stock back with SET stock:eggs 120, then take the 12 off.")
    if eggs != "108":
        more = " To start over: SET stock:eggs 120, then take 12 off once." if eggs != "120" else ""
        return report("cups_counter", False, f"The egg stock should be 12 lower than the 120 it started at.{more}", "108", eggs)
    report("cups_counter", True, "Three orders are counted, and 108 eggs are left. INCR and DECRBY each do that in one step, so no other client can come in between.")


def clean_up():
    left = sorted(r.scan_iter("tmp:import:*"))
    if left:
        return report("clean_up", False, f"There {'is' if len(left) == 1 else 'are'} still {many(len(left), 'temporary key')}.", "none", ", ".join(left))
    if r.get("stock:eggs") is None:
        return report("clean_up", False, "stock:eggs was deleted too, and only the tmp:import keys had to go. Put the stock back: "
                      "SET stock:eggs 108 (or 120 if you have not taken the dozen off yet).")
    report("clean_up", True, "The leftovers are gone, and everything else is untouched.")


# ---------- chapter 3: keys that expire ----------

def otp_expiry():
    key = "otp:9876543210"
    value, ttl = r.get(key) if r.type(key) == "string" else None, r.ttl(key)
    if ttl == -2:
        return report("otp_expiry", False, f"There is no {key}: it was never stored, or its time is over already. EX counts seconds, and 5 minutes is 300 of them. "
                      "Store the code again, then press Check.")
    if value != "4821":
        return report("otp_expiry", False, f"{key} should hold the login code 4821.", "4821", str(value))
    if ttl == -1:
        return report("otp_expiry", False, f"{key} never expires. A login code must disappear on its own.", "300 seconds or a little less", "no timer")
    if ttl > 300:
        return report("otp_expiry", False, f"{key} lives too long: 5 minutes is 300 seconds.", "300 seconds or a little less", f"{ttl} seconds")
    if ttl < 120:
        return report("otp_expiry", False, f"{key} has only {ttl} seconds left, and 5 minutes is 300 seconds. If you stored it a few minutes ago, "
                      "store it again and press Check.", "300 seconds or a little less", f"{ttl} seconds")
    report("otp_expiry", True, f"The login code disappears by itself in {ttl} seconds.")


def session_ttl():
    key = "session:7f3a"
    ttl = r.ttl(key)
    if ttl == -2:
        return report("session_ttl", False, f"{key} is gone (its time ran out, or it was deleted). Bring it back with: basket-data 3 (your files stay as they are).")
    if r.get(key) != SESSION:
        return report("session_ttl", False, f"The value of {key} changed. Add a timer without writing the key again. The old value is back after: basket-data 3", SESSION, r.get(key))
    if ttl == -1:
        return report("session_ttl", False, f"{key} still has no timer.", "about 1800 seconds", "no timer")
    if ttl > 1800 or ttl < 1200:
        late = " If you set the timer some time ago, set it again and press Check." if ttl < 1200 else ""
        return report("session_ttl", False, f"{key} ends in {ttl} seconds, and 30 minutes is 1800 seconds.{late}", "1800 seconds or a little less", f"{ttl} seconds")
    report("session_ttl", True, f"The session now ends on its own: {ttl} of its 1800 seconds are left.")


def keep_forever():
    key = "promo:diwali"
    ttl = r.ttl(key)
    if ttl == -2:
        return report("keep_forever", False, f"{key} is gone: its hour is over, or a command deleted it. (EXPIRE with a time of 0 or less, such as -1, deletes a key at once.) "
                      f'Store it again with SET {key} "{PROMO}" EX 3600, then take the timer off.')
    if r.get(key) != PROMO:
        return report("keep_forever", False, f'The offer in {key} changed. Put the old text back with SET {key} "{PROMO}" EX 3600, then take the timer off.', PROMO, r.get(key))
    if ttl != -1:
        return report("keep_forever", False, f"{key} still has a timer.", "no timer (-1)", f"{ttl} seconds left")
    report("keep_forever", True, "The promo is here to stay.")


# ---------- chapter 4: hashes and lists ----------

def menu_hash():
    want = {"rice": "60", "dal": "120", "mangoes": "300"}
    if kind("catalogue") == "none":
        return report("menu_hash", False, "There is no key named catalogue yet.")
    if kind("catalogue") != "hash":
        return report("menu_hash", False, f"catalogue is a {kind('catalogue')}, not a hash. DEL catalogue and make it with HSET.", "hash", kind("catalogue"))
    got = r.hgetall("catalogue")
    if got != want:
        extra = sorted(set(got) - set(want))
        more = f" HDEL catalogue {' '.join(extra)} takes out what does not belong." if extra else " HSET overwrites a wrong price."
        return report("menu_hash", False, f"Something in the catalogue is not right. {difference(got, want)}{more}", json.dumps(want), json.dumps(got))
    report("menu_hash", True, "Three items, three prices, one key.")


def customer_profile():
    key = "customer:42"
    if kind(key) == "none":
        return report("customer_profile", False, f"There is no {key} yet.")
    if kind(key) != "hash":
        return report("customer_profile", False, f"{key} is a {kind(key)}, not a hash. DEL {key} and make it with HSET.", "hash", kind(key))
    want = {"name": "Asha", "orders": "8", "tier": "gold"}
    got = r.hgetall(key)
    if got != want:
        why = ("orders is still 7: the order that she has just placed is missing. Add 1 to that field." if got.get("orders") == "7"
               else f"{difference(got, want)} HSET overwrites a wrong field, HDEL removes one.")
        return report("customer_profile", False, f"Asha's profile is not right yet. {why}", json.dumps(want), json.dumps(got))
    report("customer_profile", True, "Asha: 8 orders, gold tier, all in one hash.")


def order_queue():
    key, over = "orders:pending", " To start over: DEL orders:pending."
    if kind(key) == "none":
        return report("order_queue", False, "There is no orders:pending list yet.")
    if kind(key) != "list":
        return report("order_queue", False, f"{key} is a {kind(key)}, not a list. DEL {key} and start again.", "list", kind(key))
    got = r.lrange(key, 0, -1)
    if got == ["o3", "o2"]:
        return report("order_queue", True, "First in, first out: o1 is being packed, o2 and o3 wait their turn.")
    turned = "The orders stand the other way round in your list, the oldest first: they were pushed on the right. Push them on the left." + over
    why = {("o3", "o2", "o1"): "All three orders are still waiting. Now take out the oldest one.",
           ("o1", "o2"): "o3 was taken out, the newest order. Either the orders went in and came out at the same end, or they were pushed in another order "
                         "than o1, o2, o3." + over,
           ("o2", "o1"): "o3 was taken out, the newest order. The oldest one waits at the other end." + over,
           ("o1", "o2", "o3"): turned, ("o2", "o3"): turned,
           ("o3",): "Only o3 is left: two orders were taken out, and the packing team takes one." + over}
    found = f"The list holds {', '.join(got[:5])}{' and more' if len(got) > 5 else ''}. It should hold o3, o2: the two newest orders, newest first."
    if [g.strip().lower() for g in got] == ["o3", "o2"]:
        found = f"The list holds {', '.join(got)}, and the orders are called o3 and o2: capital letters and spaces count."
    report("order_queue", False, why.get(tuple(got), found + over), '["o3", "o2"]', json.dumps(got))


# ---------- chapter 5: sets and sorted sets ----------

def unique_visitors():
    key = "visitors:today"
    if kind(key) == "none":
        return report("unique_visitors", False, "There is no visitors:today set yet.")
    if kind(key) != "set":
        return report("unique_visitors", False, f"{key} is a {kind(key)}, not a set. DEL {key} and start again.", "set", kind(key))
    got = r.smembers(key)
    if got != {"asha", "ravi", "meera"}:
        return report("unique_visitors", False, f"The set should hold each of this morning's visitors once. {names_wrong(got, {'asha', 'ravi', 'meera'})} "
                      "SADD adds a member, SREM takes one out.", "asha, meera, ravi", ", ".join(sorted(got)))
    report("unique_visitors", True, "Five visits, three people.")


def common_customers():
    if r.smembers("customers:kothrud") != KOTHRUD or r.smembers("customers:baner") != BANER:
        return report("common_customers", False, "The two store sets are not what they were: the first key of a STORE command is the one that gets written. " + again(5))
    key = "customers:both"
    if kind(key) == "none":
        return report("common_customers", False, "There is no customers:both set yet.")
    if kind(key) != "set":
        return report("common_customers", False, f"{key} is a {kind(key)}, not a set. DEL {key} and start again.", "set", kind(key))
    want, got = KOTHRUD & BANER, r.smembers(key)
    if got != want:
        return report("common_customers", False, f"customers:both should hold exactly the people who are in both store sets. {names_wrong(got, want)}",
                      ", ".join(sorted(want)), ", ".join(sorted(got)))
    report("common_customers", True, f"{len(want)} customers order from both stores.")


def top_sellers():
    want = [["mangoes", 120.0], ["rice", 80.0], ["dal", 50.0]]
    if kind("sales:today") == "none":
        return report("top_sellers", False, "There is no key named sales:today yet.")
    if kind("sales:today") != "zset":
        return report("top_sellers", False, f"sales:today is a {kind('sales:today')}, not a sorted set. DEL sales:today and start again.", "zset", kind("sales:today"))
    got = [[m, s] for m, s in r.zrange("sales:today", 0, -1, desc=True, withscores=True)]
    if got != want:
        scores = {m: int(s) if s.is_integer() else s for m, s in got}
        why = {5: "dal has a score of 5: ZADD replaced its 45 instead of adding to it. Put the 45 back, then add 5.",
               45: "dal still has 45: its 5 extra packets are missing."}.get(scores.get("dal"))
        if not why:
            why = difference(scores, {m: int(s) for m, s in want}).replace("field", "member") + " ZADD sets a score, ZREM takes a member out."
        return report("top_sellers", False, why, json.dumps(want), json.dumps(got))
    report("top_sellers", True, "Best sellers, in order, kept sorted by Redis itself.")


# ---------- chapter 12: streams ----------

ORDERS = [("o1", "rice"), ("o2", "dal"), ("o3", "mangoes")]


def orders_stream():
    key = "orders:stream"
    if kind(key) == "none":
        return report("orders_stream", False, "There is no orders:stream yet.")
    if kind(key) != "stream":
        return report("orders_stream", False, f"{key} is a {kind(key)}, not a stream. DEL {key} and start again.", "stream", kind(key))
    got = [(f.get("order"), f.get("item")) for _, f in r.xrange(key)]
    if got != ORDERS:
        why = f"It has {many(len(got), 'entry').replace('entrys', 'entries')}, and it should have 3."
        for n, (have, want) in enumerate(zip(got, ORDERS), 1):
            if have != want:
                why = (f"Entry {n} has no field {'order' if have[0] is None else 'item'}." if None in have
                       else f"Entry {n} says {have[0]} {have[1]}, and it should say {want[0]} {want[1]}.")
                break
        return report("orders_stream", False, f"The stream should hold the three orders, oldest first, each with an order and an item field. {why} To start over: DEL orders:stream.",
                      json.dumps(ORDERS), json.dumps(got))
    report("orders_stream", True, "Three orders in the stream, in order, kept even after they are read.")


def kitchen_group():
    key, over = "orders:stream", " To start over: XGROUP DESTROY orders:stream packing."
    if kind(key) != "stream" or not r.xlen(key):
        return report("kitchen_group", False, "Add the orders to orders:stream first.")
    groups = {g["name"]: g for g in r.xinfo_groups(key)}
    if "packing" not in groups:
        return report("kitchen_group", False, "There is no consumer group called packing on orders:stream.")
    pending = r.xpending_range(key, "packing", "-", "+", 10)
    owners = {p["consumer"] for p in pending}
    ids = [i for i, _ in r.xrange(key)]
    waiting = [p["message_id"] for p in pending]
    if waiting == ids[1:] and owners == {"packer1"}:
        return report("kitchen_group", True, "packer1 finished o1; o2 and o3 stay on the packing list, safe even if packer1 crashes.")
    order = lambda i: [int(n) for n in i.split("-")]
    unread = [i for i in ids if order(i) > order(groups["packing"]["last-delivered-id"])]
    if len(unread) == len(ids):
        why = "The group exists, but nobody has read from it yet."
    elif unread:
        why = (f"The group has handed out only {len(ids) - len(unread)} of the {len(ids)} orders. COUNT says how many entries one XREADGROUP may hand out at most. "
               "Let packer1 read the rest too: they then wait in the pending list.")
    elif waiting == ids:
        why = "packer1 has read all three orders. Now acknowledge the first one."
    elif not pending:
        why = ("All three orders were acknowledged, and only the first one is packed." if groups["packing"].get("entries-read")
               else "The group has never seen the three orders. It was created with $, which means: only entries added from now on.") + over
    elif owners != {"packer1"}:
        why = "The orders should be held by packer1 (small letters, no space)." + over
    else:
        why = "packer1 should have read all three orders and acknowledged only the first." + over
    report("kitchen_group", False, why, "o2 and o3 pending for packer1", f"{len(pending)} pending: {', '.join(sorted(owners)) or 'none'}")


def reclaim_stuck():
    key = "payments:stream"
    if kind(key) != "stream":
        return report("reclaim_stuck", False, "payments:stream is gone. " + again(12))
    if len(r.xrange(key)) != 2:
        return report("reclaim_stuck", False, "Both payments must stay in the stream: acknowledge them, do not delete them. " + again(12))
    if "billing" not in {g["name"] for g in r.xinfo_groups(key)}:
        return report("reclaim_stuck", False, "The group billing is gone. " + again(12))
    pending = r.xpending_range(key, "billing", "-", "+", 10)
    owners = {p["consumer"] for p in pending}
    consumers = {c["name"] for c in r.xinfo_consumers(key, "billing")}
    if pending:
        why = (f"worker-2 holds {many(len(pending), 'payment')} now. The last step is missing: acknowledge {'it' if len(pending) == 1 else 'them'}." if owners == {"worker-2"}
               else f"{many(len(pending), 'payment')} still {'waits' if len(pending) == 1 else 'wait'} for {' and '.join(sorted(owners))}.")
        return report("reclaim_stuck", False, why, "0 pending", f"{len(pending)} pending")
    if "worker-2" not in consumers:
        return report("reclaim_stuck", False, "The payments were acknowledged, but never handed to worker-2. Claim them first, then acknowledge. " + again(12))
    report("reclaim_stuck", True, "worker-2 took over the crashed worker's payments and finished them.")


# ---------- chapter 13: measuring Redis ----------

def slow_entries():
    """(key, command, microseconds) of every slow log entry, newest first."""
    got = []
    for entry in r.slowlog_get(1000):
        words = entry["command"].decode(errors="replace").split() if isinstance(entry["command"], bytes) else str(entry["command"]).split()
        got.append((words[1] if len(words) > 1 else "", words[0].upper() if words else "", entry["duration"]))
    return got


def slow_key_found():
    night = [e for e in slow_entries() if e[0].startswith("report:")]
    worst_key, worst_cmd, _ = max(night, key=lambda e: e[2], default=("report:2025", "ZRANGE", 0))
    key, cmd = (r.get("answer:slow_key") or "").strip(), (r.get("answer:slow_command") or "").strip().upper()
    empty = "" if night else (" (The slow log is empty now: it lives in memory only, so a restart of the servers or SLOWLOG RESET clears it. "
                              "Play last night's commands again with: basket-data 13)")
    if not key or not cmd:
        return report("slow_key_found", False, "Store what you found: the key in answer:slow_key and the command name in answer:slow_command." + empty)
    if key != worst_key and key in {e[0] for e in night}:
        return report("slow_key_found", False, f"{key} is in the slow log, but it is not the slowest entry. Compare the durations (the third field, in microseconds).",
                      "the slowest entry's key", key)
    if key != worst_key:
        return report("slow_key_found", False, "That key is not the one behind last night's slowest command." + empty, "the slowest entry's key", key)
    if cmd != worst_cmd:
        return report("slow_key_found", False, "Right key, but the command is not the one the slow log shows for it. Store its name alone, without the arguments.", "the command name in that entry", cmd)
    size = {"ZRANGE": "it returned all 100,000 orders of the report", "SMEMBERS": "it returned the whole set", "LRANGE": "it returned the whole list"}.get(cmd, "one big answer")
    report("slow_key_found", True, f"{cmd} on {key}: {size} in one go, and everyone else had to wait meanwhile.")


def slowlog_config():
    cfg = r.config_get("slowlog*")
    slower, length = int(cfg["slowlog-log-slower-than"]), int(cfg["slowlog-max-len"])
    if slower < 0:
        return report("slowlog_config", False, "The slow log is still switched off (a negative threshold logs nothing).", "10 ms, in microseconds", str(slower))
    if slower == 0:
        return report("slowlog_config", False, "A threshold of 0 logs every single command, which hides the slow ones.", "10 ms, in microseconds", "0")
    if slower < 1000:
        return report("slowlog_config", False, f"That is {slower} microseconds, so ordinary commands would fill the log. The unit is microseconds: 1 ms is 1000 of them.",
                      "10 ms, in microseconds", str(slower))
    if slower > 10000:
        return report("slowlog_config", False, f"That is {slower / 1000:g} ms: a command that takes 10 ms would not be logged.", "10 ms, in microseconds", str(slower))
    if length < 1000:
        return report("slowlog_config", False, f"The slow log keeps only {length} entries, so one bad minute pushes out the evidence.", "1000 or more", str(length))
    report("slowlog_config", True, f"The slow log is on again: every command slower than {slower / 1000:g} ms is kept, the last {length:,} of them.")


# ---------- chapter 14: memory and eviction ----------

def find_big_key():
    if r.exists("debug:log"):
        size = r.memory_usage("debug:log") or 0
        return report("find_big_key", False, f"Something huge is still eating memory: one key holds {size / 1_048_576:.0f} MB.", "that key gone", "still there")
    carts = [f"cart:{c}" for c in (41, 42, 43, 44, 45)]
    if r.exists(*carts) != len(carts):
        return report("find_big_key", False, "Customers' carts are gone too. Only one key had to go. Start the incident again with: basket-data 14 (your files stay as they are).",
                      "the five carts still there", f"{r.exists(*carts)} of 5")
    seen, note = stats(), ""
    if calls(seen, "del") and not calls(seen, "unlink"):
        note = (f" You used DEL: freeing this list held everyone up for {calls(seen, 'del', 'usec') / 1000:.1f} ms. "
                "On a big hash or set it takes far longer, so make UNLINK your habit.")
    report("find_big_key", True, "The runaway debug log is gone, and nothing else was touched." + note)


def eviction_policy():
    policy = r.config_get("maxmemory-policy")["maxmemory-policy"]
    if policy == "noeviction":
        return report("eviction_policy", False, "With noeviction, a full Redis refuses every write again.", "a policy that evicts cache entries", policy)
    if policy.startswith("allkeys"):
        return report("eviction_policy", False, f"{policy} may also evict carts, sessions and counters: data that is not a cache.",
                      "evict only keys that have a TTL", policy)
    try:
        r.set("lab:probe", "ok", ex=5)
    except redis.exceptions.ResponseError as e:
        return report("eviction_policy", False, f"Redis still refuses writes: {e}")
    report("eviction_policy", True, f"{policy}: when Redis fills up, it drops cache entries (keys with a TTL), never real data.")


# ---------- chapter 15: persistence ----------

def aof_on():
    cfg = r.config_get("append*")
    if cfg.get("appendonly") != "yes":
        return report("aof_on", False, "The append-only file is off: a restart loses everything since the last snapshot.", "appendonly yes", cfg.get("appendonly"))
    if cfg.get("appendfsync") != "everysec":
        hint = "waits for the disk on every write" if cfg.get("appendfsync") == "always" else "leaves the moment of writing to the operating system"
        return report("aof_on", False, f"appendfsync is {cfg.get('appendfsync')}, which {hint}.", "everysec", cfg.get("appendfsync"))
    report("aof_on", True, "Every write is logged, and a crash can lose about one second of writes.")


def fresh_snapshot():
    for _ in range(50):  # a snapshot that was just started
        info = r.info("persistence")
        if not info.get("rdb_bgsave_in_progress"):
            break
        time.sleep(0.2)
    seen = stats()
    before = int(r.get("lab:ch15:saves") or 0)  # gone after a restart, and then the server counts from 0 again
    if info.get("rdb_last_bgsave_status") != "ok":
        return report("fresh_snapshot", False, "The last snapshot failed.", "ok", info.get("rdb_last_bgsave_status"))
    if calls(seen, "save") and not calls(seen, "bgsave"):
        return report("fresh_snapshot", False, f"There is a new snapshot, but SAVE stopped every client while it wrote ({calls(seen, 'save', 'usec') / 1000:.0f} ms here). "
                      "Take it again with the command that works in the background.", "BGSAVE", "SAVE")
    if int(info.get("rdb_saves", 0)) <= before and not calls(seen, "bgsave"):
        return report("fresh_snapshot", False, "There is no snapshot since persistence was turned off.", "a snapshot taken now", "an old one")
    if not r.config_get("save")["save"]:
        return report("fresh_snapshot", False, "The snapshot is there, but it is the last one: the schedule (CONFIG GET save) is still empty, so no other will follow by itself.",
                      "a schedule such as 3600 1", "an empty schedule")
    report("fresh_snapshot", True, f"A fresh snapshot is on disk, and new ones follow by themselves (save {r.config_get('save')['save']}).")


# ---------- chapter 16: replication and clusters ----------

def replica_sync():
    main = r.info("replication")
    if main.get("role") != "master" and main.get("master_host") == "replica":
        return report("replica_sync", False, "The command went the wrong way round: the main Redis was told to copy the second server. So it threw away its own data and took over what the "
                      "second one holds, which is nothing on a fresh server. Send REPLICAOF NO ONE to the main Redis (plain redis-cli), store the name again if it is gone (SET shop:name Basket), "
                      "then send the right command to the second server (-h replica). The data of an earlier chapter comes back with basket-data and its number.",
                      "redis: a primary", "redis: a replica of the second server")
    if main.get("role") != "master":
        return report("replica_sync", False, f"The main Redis itself was made a replica (of {main.get('master_host')}), so it refuses writes. "
                      "Send REPLICAOF NO ONE to it (plain redis-cli), then the right command to the other server (-h replica).", "redis: a primary", "redis: a replica")
    try:
        r2 = redis.Redis(host="replica", decode_responses=True, socket_timeout=5)
        info = r2.info("replication")
    except Exception as e:
        return report("replica_sync", False, f"Could not reach the replica: {e}")
    if info.get("role") != "slave":
        return report("replica_sync", False, "The second server is still on its own, not a replica.", "role:slave", f"role:{info.get('role')}")
    if info.get("master_host") != "redis" or info.get("master_port") != 6379:
        return report("replica_sync", False, "The second server tries to copy the wrong server.", "redis, port 6379", f"{info.get('master_host')}, port {info.get('master_port')}")
    for _ in range(40):  # the first copy takes a moment
        if info.get("master_link_status") == "up":
            break
        time.sleep(0.25)
        info = r2.info("replication")
    if info.get("master_link_status") != "up":
        return report("replica_sync", False, "The replica is not connected to the main Redis yet. Wait a few seconds and press Check again.", "master_link_status:up", f"master_link_status:{info.get('master_link_status')}")
    probe = f"lab:probe:{random.randint(1, 10**9)}"
    r.set(probe, "hello", ex=30)
    for _ in range(30):
        if r2.get(probe) == "hello":
            return report("replica_sync", True, "Writes on the main Redis appear on the replica within moments.")
        time.sleep(0.1)
    report("replica_sync", False, "A new write did not reach the replica within 3 seconds.")


def hash_tags():
    def named(ending):
        """Customer 42's keys with this ending. A brace may stand anywhere in the name: {customer:42}:cart, customer:{42}:cart."""
        return [k for k in r.scan_iter(match=f"*{ending}", count=1000) if re.search(r"customer:42(?!\d)", re.sub("[{}]", "", k))]

    carts, wishes = named(":cart"), named(":wishlist")
    if not carts or not wishes:
        gone = " and ".join(w for w, there in (("cart (a hash, its name ends in :cart)", carts), ("wishlist (a set, its name ends in :wishlist)", wishes)) if not there)
        near = sorted(k for k in r.scan_iter(match="*42*", count=1000) if re.search("cart|wish", k, re.I) and k not in carts + wishes and k != "cart:42")
        return report("hash_tags", False, f"There is no {gone} of customer 42 yet. Both names must contain customer:42."
                      + (f" (Found, but with another name: {', '.join(near[:3])}.)" if near else ""))
    # A learner often makes the untagged keys first and the tagged ones after: judge the best pair, not the first found.
    pairs = sorted(((c, w) for c in carts for w in wishes), key=lambda p: key_slot(p[0].encode()) != key_slot(p[1].encode()))
    cart, wish = pairs[0]
    if kind(cart) != "hash" or r.hget(cart, "rice") != "2":
        return report("hash_tags", False, f"{cart} should be a hash with rice = 2.")
    if kind(wish) != "set" or not r.sismember(wish, "mangoes"):
        return report("hash_tags", False, f"{wish} should be a set containing mangoes.")
    a, b = key_slot(cart.encode()), key_slot(wish.encode())
    if a != b:
        return report("hash_tags", False, f"In a Redis Cluster, {cart} goes to slot {a} and {wish} to slot {b}: different servers, no commands across both.",
                      "the same slot", f"slots {a} and {b}")
    tag = re.search(r"\{([^}]+)\}", cart)
    if tag and "42" not in tag[1]:
        return report("hash_tags", False, f"{cart} and {wish} share slot {a}, but the tag is {{{tag[1]}}}, without the 42. Every customer's keys with this tag would land in that one slot, "
                      "on one server. The part in the braces must say which customer it is.", "a tag with 42 in it", f"{{{tag[1]}}}")
    report("hash_tags", True, f"Both keys hash to slot {a}: a cluster keeps customer 42 together.")


# ---------- chapter 17: capstone ----------

def unlink_culprit():
    if r.exists("analytics:raw"):
        return report("unlink_culprit", False, "The big key behind the slow log entries is still there.", "removed", "still there")
    if r.exists("session:s1", "session:s30000") < 2:
        return report("unlink_culprit", False, "The 30,000 sessions are gone too. Did you run FLUSHALL? Only one key had to go. " + again(17))
    seen = stats()
    # Freeing a hash of this size inside the command takes milliseconds. The statistics remember it even after SLOWLOG RESET.
    froze = max([d for k, c, d in slow_entries() if c == "DEL" and k == "analytics:raw"] + [calls(seen, "del", "usec") if calls(seen, "del", "usec") > 1000 else 0])
    if froze:
        return report("unlink_culprit", False, f"It is gone, but DEL froze Redis for {froze / 1000:.0f} ms while it freed the key: the cure did what the disease did. "
                      "Bring the key back with basket-data 17 (your files stay as they are) and remove it without the freeze.", "freed in the background", "DEL")
    by_timer = any(calls(seen, c) for c in ("expire", "pexpire", "expireat", "pexpireat"))
    if by_timer and not calls(seen, "unlink") and not calls(seen, "hdel"):
        return report("unlink_culprit", False, "It is gone, but it went by a timer, and an expired key is freed the way DEL does it: all at once, while everyone waits. "
                      "Bring it back with basket-data 17 (your files stay as they are) and remove it without the freeze.", "freed in the background", "EXPIRE")
    report("unlink_culprit", True, "The culprit is gone, and nobody had to wait for it.")


# ---------- the app (chapters 6 to 11 and 17): helpers ----------

def metric(name, value, target, better="lower"):
    print("@@METRIC " + json.dumps({"name": name, "value": value, "target": target, "better": better}), flush=True)


def together(n, call):
    """n requests at the same moment: the only honest test of a race."""
    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(lambda i: call(i), range(n)))


class Crashed(Exception):
    """The learner's code raised an error."""


def route(method, path):
    """GET /price/{item} and GET /price/{name} are the same route."""
    return f"{method.upper()} {re.sub(r'{[^}]*}', '{}', path)}"


def running_app():
    """The title and the routes of the app on port 8000, as FastAPI lists them itself. Empty when it cannot say."""
    try:
        about = requests.get(f"{APP}/openapi.json", timeout=10).json()
        return str(about["info"]["title"]), [route(m, path) for path, methods in about["paths"].items() for m in methods]
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return "", []


def wrong_app(task):
    """Does the app of another chapter run? A 404 is no proof of that: a right answer may be a 404 too. So ask the app what it is."""
    title, routes = running_app()
    folder = FOLDER[task]
    swap = f"Stop it (Ctrl+C in its terminal) and start this one: {start_hint(task)}"
    runs = re.search(r"\(chapter (\d+)\)", title)
    if runs and int(runs[1]) != int(folder[:2]):
        return f"The app on port 8000 is the one of chapter {int(runs[1])}. {swap}"
    if not routes:
        return None
    try:
        with open(f"{FILES}/{folder}/app.py", encoding="utf-8") as f:
            source = f.read()
    except OSError:
        source = ""
    for wanted in ROUTES[task]:
        method, path = wanted.split()
        if route(method, path) in routes:
            continue
        if re.search("[\"']" + re.sub(r"{[^}]*}", "{[^}]*}", path) + "[\"']", source):
            return f"The app on port 8000 has no {wanted}, although your {folder}/app.py has it. So another app runs there. {swap}"
        return (f'Your {folder}/app.py has no {wanted} any more. The starter has the line @app.{method.lower()}("{path}") above the function: put it back, '
                "because Check and the other Basket services call exactly this address.")
    if "GET /savings" in routes and "GET /savings" not in ROUTES[task] and "/savings" not in source:
        return f"The app on port 8000 is the one of chapter 8. {swap}"
    return None


def body(resp):
    """The JSON of an answer, or its text when it is no JSON."""
    try:
        return resp.json()
    except ValueError:
        return resp.text[:200]


def field(resp, name):
    """One field of a JSON answer, or None when there is no such field."""
    got = body(resp)
    return got.get(name) if isinstance(got, dict) else None


def call(task, method, path, may_fail=False, **kw):
    resp = requests.request(method, f"{APP}{path}", timeout=kw.pop("timeout", 10), **kw)
    if resp.status_code == 500 and not may_fail:
        raise Crashed(f"{method} {path} answered 500: your code raised an error. The terminal where the app runs shows which line.")
    return resp


class Watch:
    """MONITOR: every command Redis receives while the learner's app works. Use no Redis commands of our own meanwhile."""

    def __enter__(self):
        self.sock = socket.create_connection(("redis", 6379), timeout=10)
        self.sock.sendall(b"MONITOR\r\n")
        self.lines = self.sock.makefile("rb")
        self.lines.readline()
        self.seen = []  # (from a script?, the words of the command, the first one in capitals)
        return self

    def __exit__(self, *_):
        end = f"lab:watch:{random.randint(1, 10**12)}"
        r.echo(end)
        try:
            for raw in self.lines:
                line = raw.decode(errors="replace")
                words = [w.replace('\\"', '"') for w in re.findall(r'"((?:[^"\\]|\\.)*)"', line)]
                if end in words:
                    break
                if words:
                    self.seen.append((" lua]" in line, [words[0].upper(), *words[1:]]))
        finally:
            self.sock.close()

    def used(self, *names):
        """The commands with one of these names that the app sent itself (not from inside a script)."""
        return [w for lua, w in self.seen if not lua and w[0] in names]

    def scripts(self):
        return self.used("EVAL", "EVALSHA", "EVAL_RO", "EVALSHA_RO", "FCALL")

    def taken(self, key=None):
        """SET ... NX and SETNX, also from inside a script: "is it free?" and "take it" in one step."""
        return [w for _, w in self.seen if (w[0] == "SETNX" or (w[0] == "SET" and "NX" in [x.upper() for x in w[3:]])) and key in (None, w[1])]

    def lifetimes(self, key):
        """The lifetimes this key was given, in milliseconds: with SET ... EX or PX, or with EXPIRE and its relatives."""
        def ms(unit, number):
            number = float(number)
            return {"EX": number * 1000, "PX": number, "EXAT": (number - time.time()) * 1000, "PXAT": number - time.time() * 1000}[unit]

        got = []
        for _, w in self.seen:
            if len(w) > 2 and w[1] == key and w[0] in ("SET", "EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT"):
                options = [x.upper() for x in w]
                if w[0] != "SET":
                    got.append(ms({"EXPIRE": "EX", "PEXPIRE": "PX", "EXPIREAT": "EXAT", "PEXPIREAT": "PXAT"}[w[0]], w[2]))
                got += [ms(unit, w[i + 1]) for i, unit in enumerate(options) if w[0] == "SET" and i > 2 and unit in ("EX", "PX", "EXAT", "PXAT")]
        return got

    def story(self, lock, key):
        """What was done to a lock and to the key it protects, in order: take, look, write, free."""
        steps = []
        for _, w in self.seen:
            options = [x.upper() for x in w[3:]]
            if len(w) < 2 or w[0] in ("EVAL", "EVALSHA", "FCALL", "WATCH"):  # what a script does follows in lines of its own
                continue
            if w[1] == lock:
                steps += ["take"] if w[0] == "SETNX" or (w[0] == "SET" and "NX" in options) else ["free"] if w[0] in ("DEL", "UNLINK", "DELEX", "GETDEL") else []
            elif key in w[1:]:
                once = w[0] == "SETNX" or (w[0] == "SET" and "NX" in options)  # looks and writes in one step
                steps += ["look", "write"] if once else ["write"] if w[0] in ("SET", "SETEX", "PSETEX", "GETSET", "HSET", "MSET") else ["look"]
        return steps


def lock_trouble(watch, key, longest, needed=0):
    """What is wrong with the way this lock was taken: (message, expected, actual), or None. Times in milliseconds."""
    if not watch.taken(key):
        others = sorted({w[1] for w in watch.taken()})
        if others:
            return f"The lock should be called {key}, and your app took {others[0]}. Other programs look for it under its right name.", key, others[0]
        return ("Redis saw no SET with NX for the lock: your app looks at the lock and takes it in separate steps, or keeps it in Python, "
                "where a second copy of the app cannot see it.", "SET ... NX, one step", "no NX")
    lifetimes = watch.lifetimes(key)
    if not lifetimes:
        return (f"{key} is taken without a lifetime. If the request that holds it crashes, nobody ever removes it, and everybody after it is turned away "
                "or waits in vain.", f"a lifetime of {seconds(longest)}", "no lifetime")
    if max(lifetimes) > longest + 50:
        return (f"{key} is taken for {seconds(max(lifetimes))}. If the request that holds it crashes, it is blocked for all that time. The task says {longest / 1000:g}. "
                "(ex counts seconds, px counts milliseconds.)", seconds(longest), seconds(max(lifetimes)))
    if min(lifetimes) < needed:
        return (f"{key} is taken for {seconds(min(lifetimes))}, and the work it protects takes longer than that. The lock would be gone while its owner is still busy. "
                "(ex counts seconds, px counts milliseconds.)", seconds(longest), seconds(min(lifetimes)))
    return None


def still_there(key):
    """Is the key still there a moment after the answer?"""
    for _ in range(4):
        if not r.exists(key):
            return False
        time.sleep(0.1)
    return True


# ---------- chapter 6: Redis from Python ----------

def profile_api():
    cid = random.randint(900_000, 999_999)
    r.hset(f"customer:{cid}", mapping={"name": "Zoya", "orders": "12", "tier": "silver"})
    try:
        got = call("profile_api", "GET", f"/customers/{cid}")
        missing = call("profile_api", "GET", f"/customers/{cid + 1}", may_fail=True)
    finally:
        r.delete(f"customer:{cid}")
    want = {"id": cid, "name": "Zoya", "orders": 12, "tier": "silver"}
    if got.status_code == 501:
        return report("profile_api", False, f"GET /customers/{cid} still answers 501, \"Not written yet\". Save app.py after you change it.", "200", "501")
    if got.status_code != 200:
        return report("profile_api", False, f"GET /customers/{cid} answered {got.status_code}, although customer {cid} exists.", "200", f"{got.status_code} {got.text[:120]}")
    wrong = difference(body(got), want)
    if wrong:
        return report("profile_api", False, f"Check stored customer {cid} (Zoya, 12 orders, silver) and asked your API for this customer. {wrong}", json.dumps(want), json.dumps(body(got)))
    if missing.status_code != 404:
        why = " Your code raised an error, because the hash of this customer is empty. Look whether it is, before you read its fields." if missing.status_code == 500 else ""
        return report("profile_api", False, f"A customer that does not exist must get a 404, and GET /customers/{cid + 1} answered {missing.status_code}.{why}", "404", str(missing.status_code))
    report("profile_api", True, "Profiles come straight from the hash, with the right types.")


def bulk_import():
    r.delete("sales:import")
    reads = lambda: int(r.info("stats")["total_reads_processed"])
    before = reads()
    t0 = time.monotonic()
    resp = call("bulk_import", "POST", "/import", timeout=60)
    ms = (time.monotonic() - t0) * 1000
    trips = reads() - before - 1  # minus our own INFO
    metric("round_trips", trips, 100)
    if resp.status_code != 200:
        return report("bulk_import", False, f"POST /import answered {resp.status_code}.", "200", f"{resp.status_code} {resp.text[:120]}")
    if r.hlen("sales:import") != 2000 or r.hget("sales:import", "store01:rice") != "79":
        none = " A pipeline sends nothing until you execute it." if r.hlen("sales:import") == 0 else ""
        return report("bulk_import", False, f"sales:import does not hold the 2000 rows of data/sales.csv.{none}", "2000 fields", f"{r.hlen('sales:import')} fields")
    if trips > 100:
        return report("bulk_import", False, f"Redis had to read from the network about {trips} times for this import, so your app waited about {trips} times. At 0.5 ms each in production, that is {trips * 0.5 / 1000:.1f} s.",
                      "a handful of times", f"about {trips}")
    if body(resp) != {"imported": 2000}:
        return report("bulk_import", False, f"The rows are all in Redis, but the answer must stay as it was. {difference(body(resp), {'imported': 2000})}", '{"imported": 2000}', json.dumps(body(resp)))
    report("bulk_import", True, f"2000 rows in {ms:.0f} ms, and Redis read from the network {many(max(trips, 1), 'time')} instead of 2000.")


# ---------- chapter 7: caching ----------

def price_cache():
    item, key = "atta", "price:atta"
    r.delete(key, "price:caviar")  # start cold, so the first call must go to the catalogue
    t0 = time.monotonic()
    first = call("price_cache", "GET", f"/price/{item}")
    cold = time.monotonic() - t0
    t0 = time.monotonic()
    second = call("price_cache", "GET", f"/price/{item}")
    warm = time.monotonic() - t0
    want = {"item": item, "price": 55}
    for resp, which in ((first, "first"), (second, "second")):
        if resp.status_code != 200 or difference(body(resp), want):
            why = f"It answered {resp.status_code}." if resp.status_code != 200 else difference(body(resp), want)
            return report("price_cache", False, f"The {which} call of /price/{item}{' (a hit)' if which == 'second' else ''} gave the wrong answer. {why}", json.dumps(want), f"{resp.status_code} {resp.text[:200]}")
    if warm > 0.7:
        return report("price_cache", False, f"The second call still took {warm:.2f} s, so nothing was read from Redis.", "a few milliseconds", f"{warm:.2f} s")
    if cold < 1.0:
        return report("price_cache", False, "The first call was fast even with an empty cache. Ask the catalogue on a miss.")
    ttl = r.ttl(key)
    if ttl == -2:
        return report("price_cache", False, f"Nothing was stored under {key}.", key, "missing")
    if ttl == -1 or ttl > 60:
        return report("price_cache", False, f"{key} must expire within 60 seconds, so price changes show up.", "60 s or less", "no expiry" if ttl == -1 else f"{ttl} s")
    odd = [call("price_cache", "GET", "/price/caviar", may_fail=True).status_code for _ in range(2)]
    r.delete("price:caviar")
    if odd != [404, 404]:
        bad = next(code for code in odd if code != 404)
        why = (" Your code raised an error. The catalogue answers None for an item it does not have, and Redis cannot store None: look for None before you store the price."
               if bad == 500 else "")
        return report("price_cache", False, f"Prices are cached, but Basket sells no caviar, so GET /price/caviar must answer 404 every time, as before. It answered {bad}.{why}", "404", str(bad))
    report("price_cache", True, f"First call {cold:.2f} s, second {warm * 1000:.0f} ms: about {cold / max(warm, 0.0005):,.0f} times faster.")


def price_invalidate():
    item, key = "bread", "price:bread"
    try:
        call("price_invalidate", "GET", f"/price/{item}")  # warm the cache with 45
        call("price_invalidate", "PUT", f"/price/{item}", json={"price": 50})
        kept = r.ttl(key)  # -2: the copy is gone; -1: a copy without a lifetime
        after = call("price_invalidate", "GET", f"/price/{item}")
        t0 = time.monotonic()
        again_ = call("price_invalidate", "GET", f"/price/{item}")  # must come from the cache again
        again_s = time.monotonic() - t0
    finally:
        requests.put(f"{APP}/price/{item}", json={"price": 45}, timeout=10)
        r.delete(key)
    got = field(after, "price") if after.status_code == 200 else after.status_code
    if got != 50:
        return report("price_invalidate", False, "After a price change, the next read still shows the old price from Redis.", "50", str(got))
    if again_s > 0.7:
        return report("price_invalidate", False, "Prices are not cached at all, so nothing can be stale. Do the cache task first.", "a cached read after the change", f"{again_s:.2f} s")
    if field(again_, "price") != 50:
        return report("price_invalidate", False, "The first read after the change shows 50, but the read after it, which comes from Redis, answers something else. The task before this one is not right yet.",
                      "50", json.dumps(field(again_, "price")))
    if kept == -1:
        return report("price_invalidate", False, f"The next read shows 50, but {key} has no lifetime any more: a plain SET drops the timer, so this copy would stay for ever. "
                      "Delete the copy instead, or give it its 60 seconds again.", "gone, or with a TTL", "TTL -1")
    report("price_invalidate", True, "A price change shows up on the very next read, and the read after that is fast again.")


# ---------- chapter 8: what the cache saves ----------

def ten_reads(task):
    """One miss, then nine hits, on counters that start at zero."""
    item = "onions"
    r.delete("price:onions", "stats:price:hits", "stats:price:misses")
    for _ in range(10):
        resp = call(task, "GET", f"/price/{item}")
        if resp.status_code != 200 or field(resp, "price") != 40:
            raise AssertionError(f"/price/{item} answered {resp.status_code} {resp.text[:120]}")


def hit_counter():
    try:
        ten_reads("hit_counter")
    except AssertionError as e:
        return report("hit_counter", False, str(e))
    hits, misses = r.get("stats:price:hits"), r.get("stats:price:misses")
    want = "9 hits, 1 miss"
    if hits is None and misses is None:
        return report("hit_counter", False, "Ten reads of /price/onions (one miss, nine hits) counted nothing in stats:price:hits and stats:price:misses.", want, "no counters")
    if (hits, misses) == ("1", "9"):
        return report("hit_counter", False, "The counters are the wrong way round: the first read is the miss, the other nine are hits.", want, "1 hit, 9 misses")
    if (hits, misses) != ("9", "1"):
        return report("hit_counter", False, f"Ten reads of /price/onions are one miss, then nine hits. Your counters say {hits or 0} hits and {misses or 0} misses.", want, f"{hits or 0} hits, {misses or 0} misses")
    odd = call("hit_counter", "GET", "/price/caviar", may_fail=True)
    if odd.status_code != 404:
        return report("hit_counter", False, f"Basket sells no caviar, so GET /price/caviar must still answer 404. It answered {odd.status_code}.", "404", str(odd.status_code))
    if (r.get("stats:price:hits"), r.get("stats:price:misses")) != ("9", "1"):
        return report("hit_counter", False, "An unknown item (GET /price/caviar, a 404) was counted too, although no price was cached for it. Count a miss only after the price is stored.",
                      want, f"{r.get('stats:price:hits') or 0} hits, {r.get('stats:price:misses') or 0} misses")
    report("hit_counter", True, "Nine hits, one miss: a 90% hit rate, counted by Redis at almost no cost.")


def savings_report():
    try:
        ten_reads("savings_report")
    except AssertionError as e:
        return report("savings_report", False, str(e))
    if (r.get("stats:price:hits"), r.get("stats:price:misses")) != ("9", "1"):
        return report("savings_report", False, "The report needs right counts first: ten reads of /price/onions should count 9 hits and 1 miss. Finish the task before this one.",
                      "9 hits, 1 miss", f"{r.get('stats:price:hits') or 0} hits, {r.get('stats:price:misses') or 0} misses")
    resp = call("savings_report", "GET", "/savings")
    if resp.status_code != 200:
        return report("savings_report", False, f"GET /savings answered {resp.status_code}.", "200", f"{resp.status_code} {resp.text[:120]}")
    got = body(resp)
    want = {"hits": 9, "misses": 1, "hit_rate": 0.9, "seconds_saved": 13.5, "rupees_saved": 0.9}
    if not isinstance(got, dict):
        return report("savings_report", False, f"/savings must answer an object with {', '.join(want)}.", json.dumps(want), json.dumps(got))
    for name, value in want.items():
        if name not in got:
            return report("savings_report", False, f"/savings has no {name} field.", json.dumps(want), json.dumps(got))
        if not isinstance(got[name], (int, float)) or abs(got[name] - value) > 0.001:
            return report("savings_report", False, f"After one miss and nine hits, {wrong_value(name, got[name], value)}", str(value), json.dumps(got[name]))
    r.mset({"stats:price:hits": 3, "stats:price:misses": 4})  # numbers that do not come out even: here the rounding shows
    few = call("savings_report", "GET", "/savings", may_fail=True)
    for name, value, places in (("hits", 3, 0), ("misses", 4, 0), ("hit_rate", 0.429, 3), ("seconds_saved", 4.5, 2), ("rupees_saved", 0.3, 2)):
        n = field(few, name)
        if not isinstance(n, (int, float)) or abs(n - value) > 0.0009 or round(n, places) != n:
            to = f" The task wants it rounded to {places} places." if places else ""
            return report("savings_report", False, f"With 3 hits and 4 misses in the counters, {name} is {json.dumps(n)}, and it should be {value}.{to}", str(value), json.dumps(n))
    r.delete("stats:price:hits", "stats:price:misses")
    empty = call("savings_report", "GET", "/savings", may_fail=True)
    if empty.status_code != 200 or field(empty, "hit_rate") != 0:
        return report("savings_report", False, "With no reads yet, /savings must answer a hit_rate of 0, not an error.", "hit_rate 0",
                      f"{empty.status_code} {empty.text[:120]}")
    report("savings_report", True, "Nine hits saved 13.5 seconds of waiting and Rs 0.90. At a million reads a day, that is real money.")


# ---------- chapter 9: the stampede ----------

def stampede_lock():
    item, lock, odd = "paneer", "lock:price:paneer", "lock:price:caviar"
    r.delete(f"price:{item}", "price:caviar", lock, odd)
    count = lambda: [int(r.get(k) or 0) for k in ("catalogue:calls", "stats:price:hits", "stats:price:misses")]
    before = count()
    with Watch() as watch:
        answers = together(30, lambda i: call("stampede_lock", "GET", f"/price/{item}", timeout=15))
    left = still_there(lock)
    asked, hits, misses = (now - then for now, then in zip(count(), before))
    metric("catalogue_calls", asked, 2)
    bad = [a for a in answers if a.status_code != 200 or field(a, "price") != 90]
    if bad:
        return report("stampede_lock", False, f"{len(bad)} of 30 requests did not get the price.", "200 and 90 for all 30", f"{bad[0].status_code} {bad[0].text[:100]}")
    if asked > 2:
        return report("stampede_lock", False, f"30 requests at once on an empty cache made {asked} calls to the slow catalogue.", "1", str(asked))
    trouble = lock_trouble(watch, lock, longest=5000, needed=1600)  # the catalogue needs 1.5 s
    if trouble:
        return report("stampede_lock", False, f"It went well this time ({many(asked, 'catalogue call')}), but there is a mistake waiting. {trouble[0]}", *trouble[1:])
    steps = watch.story(lock, f"price:{item}")
    if "write" in steps and "free" in steps[:steps.index("write")]:
        return report("stampede_lock", False, f"It went well this time ({many(asked, 'catalogue call')}), but your app frees the lock before the price is in Redis. In between, the next customer "
                      "finds neither a price nor a lock, and asks the catalogue too. Store the price first, then delete the lock.",
                      "take the lock, store the price, delete the lock", "the lock deleted first")
    if left:
        return report("stampede_lock", False, f"{many(asked, 'catalogue call')}, but {lock} is still there after everybody has an answer. If the price is gone a moment later, the next customers "
                      "wait for a winner that does not exist. The winner deletes the lock when it is done.", "the lock gone", "still there")
    if hits + misses != 30:
        return report("stampede_lock", False, f"{many(asked, 'catalogue call')}, but the counters miss something: 30 requests came in, and they counted {many(hits, 'hit')} and {misses} miss{'es' if misses != 1 else ''}. "
                      "The winner counts a miss, and everybody who finds its answer in Redis counts a hit.", "29 hits, 1 miss", f"{many(hits, 'hit')}, {misses} miss{'es' if misses != 1 else ''}")
    unknown = call("stampede_lock", "GET", "/price/caviar", may_fail=True, timeout=15)
    if unknown.status_code != 404:
        return report("stampede_lock", False, f"Basket sells no caviar, so GET /price/caviar must still answer 404. It answered {unknown.status_code}.", "404", str(unknown.status_code))
    if still_there(odd):
        r.delete(odd)
        return report("stampede_lock", False, f"GET /price/caviar got its 404 (there is no such item), but {odd} stayed behind. A raise leaves the function at once, so a delete further down never runs. "
                      "Put the delete into a finally block, which runs in every case.", "the lock gone", "still there")
    report("stampede_lock", True, f"30 requests at once, {asked} call{'s' if asked != 1 else ''} to the catalogue. The stampede is over.")


def jitter_ttl():
    items = ["rice", "dal", "mangoes", "eggs", "atta", "onions"]
    r.delete(*[f"price:{i}" for i in items])
    t0 = time.monotonic()
    answers = together(len(items), lambda i: call("jitter_ttl", "GET", f"/price/{items[i]}", timeout=15))
    took = time.monotonic() - t0  # 1.5 s, or 9 s when one lock is shared by all items: the first timers have run on since
    if any(a.status_code != 200 for a in answers):
        return report("jitter_ttl", False, "Not every price came back.", "200 for all six", str(sorted({a.status_code for a in answers})))
    ttls = [r.ttl(f"price:{i}") for i in items]
    if any(t < 0 for t in ttls):
        return report("jitter_ttl", False, "Some prices were stored without a lifetime.", "45 to 60 s each", str(ttls))
    if any(t > 60 or t < 44 - took for t in ttls):
        return report("jitter_ttl", False, f"Each lifetime should be between 45 and 60 seconds, and the six prices now have {', '.join(map(str, ttls))} seconds left.",
                      "45 to 60 s", str(ttls))
    if len(set(ttls)) == 1:
        return report("jitter_ttl", False, f"Six prices cached at the same moment all expire after {ttls[0]} s, so they also expire together.",
                      "different lifetimes", str(ttls))
    report("jitter_ttl", True, f"Six prices cached together now expire at different moments ({', '.join(map(str, ttls))} s).")


# ---------- chapter 10: atomic operations ----------

def at_the_door(n, ask):
    """n requests whose first question reaches Redis at the same moment: Redis answers nobody for half a second, all n wait at its door, and it serves
    them together. A limit that reads, compares and then adds lets the crowd through here, on a fast computer too; one that counts in one step gives the
    same exact number every time. The first round is only there to make the app open n connections to Redis, so that nobody is late in the second."""
    for phone in ("9000000002", "9000000003"):
        r.client_pause(500)
        answers = together(n, lambda i: ask(phone))
    return answers


def otp_limit():
    phone = "9000000001"
    key = f"otp:count:{phone}"
    r.delete(key)
    try:
        codes = [call("otp_limit", "POST", f"/otp/{phone}").status_code]
        started = r.pttl(key)
        time.sleep(1.5)
        codes.append(call("otp_limit", "POST", f"/otp/{phone}").status_code)
        later = r.pttl(key)
        codes += [call("otp_limit", "POST", f"/otp/{phone}").status_code for _ in range(2)]
    finally:
        ttl, type_ = r.ttl(key), r.type(key)
        r.delete(key)
    if codes != [200, 200, 200, 429]:
        return report("otp_limit", False, "Four login codes in a row should give three 200s, then a 429.", "[200, 200, 200, 429]", str(codes))
    if ttl == -2:
        return report("otp_limit", False, f"The count must live in Redis under {key}.", key, "missing")
    if ttl == -1 or ttl > 60:
        return report("otp_limit", False, f"{key} must expire within a minute, or the phone is blocked for ever.", "60 s or less", "no expiry" if ttl == -1 else f"{ttl} s")
    if type_ == "string" and started > 0 and later > started - 700:
        return report("otp_limit", False, "The minute starts again with every code: 1.5 seconds after the first code, the key had its full time back. Somebody who keeps asking would never be let in again. "
                      "Start the clock on the first code only.", "one minute from the first code", "a new minute with every code")
    try:
        crowd = [a.status_code for a in at_the_door(20, lambda number: call("otp_limit", "POST", f"/otp/{number}"))]
    finally:
        r.delete("otp:count:9000000002", "otp:count:9000000003")
    if crowd.count(200) > 3:
        return report("otp_limit", False, f"One after the other, your limit holds. But then 20 requests for one phone came at the same moment, and {crowd.count(200)} codes were sent. "
                      "Your app reads the count first and adds to it in a second step, so all of them read the same number before anybody had added one. "
                      "INCR adds one and answers with the new count in a single step: decide by that number.", "3 of 20", f"{crowd.count(200)} of 20")
    report("otp_limit", True, "Three codes go through and the fourth gets a 429, also when 20 requests come at the same moment, and the count ends one minute after the first code.")


def redeem_points():
    cid = random.randint(900_000, 999_999)
    key = f"coins:{cid}"
    r.set(key, 500)
    try:
        with Watch() as watch:
            answers = together(20, lambda i: call("redeem_points", "POST", f"/redeem/{cid}?coins=100"))
        codes = [a.status_code for a in answers]
        left = r.get(key)
        nothing = call("redeem_points", "POST", f"/redeem/{cid + 1}?coins=100", may_fail=True).status_code
        debt = r.get(f"coins:{cid + 1}")
        r.mset({f"coins:{cid + 2}": 90, f"coins:{cid + 3}": 1000})
        few = call("redeem_points", "POST", f"/redeem/{cid + 2}?coins=100", may_fail=True).status_code
        few_left = r.get(f"coins:{cid + 2}")
        other = call("redeem_points", "POST", f"/redeem/{cid + 3}?coins=250", may_fail=True)
        other_left = r.get(f"coins:{cid + 3}")
    finally:
        r.delete(key, *[f"coins:{cid + n}" for n in (1, 2, 3)])
    ok = codes.count(200)
    if ok != 5 or left != "0":
        return report("redeem_points", False, f"500 coins, 20 redemptions of 100 at once: {ok} went through and {left} coins are left.",
                      "exactly 5 through, 0 left", f"{ok} through, {left} left")
    if codes.count(409) != 15:
        return report("redeem_points", False, "The 15 that cannot be paid must get a 409.", "15 x 409", str(sorted(set(codes))))
    one_step = watch.scripts() or watch.taken() or watch.used("WATCH", "INCREX")
    if not one_step and watch.used("GET", "MGET", "GETEX") and watch.used("DECRBY", "DECR", "INCRBY", "SET"):
        return report("redeem_points", False, "It went well this time, but your app still reads the balance with GET and spends with a second command. Another request can slip in between, "
                      "and on a busy server one will. Do both in one step.", "check and spend in one step", "GET, then a second command")
    if not one_step and watch.used("DECRBY", "DECR") and watch.used("INCRBY", "INCR"):
        return report("redeem_points", False, "The numbers are right in the end, but your app spends first and gives the coins back when there were too few. In between, the balance is below zero, "
                      "and a redemption that could be paid is refused. When the balance is too low, nothing may change: check and spend in one step.", "check and spend in one step", "spend, then give back")
    if nothing != 409 or debt not in (None, "0"):
        why = " Your script or your code raised an error: a missing key gives no number." if nothing == 500 else f" The balance is {debt} now." if debt not in (None, "0") else ""
        return report("redeem_points", False, f"A customer who never had any coins must get a 409 too, and got {nothing}.{why}", "409", str(nothing))
    paid = [a for a in answers if a.status_code == 200]
    lefts = sorted((field(a, "left") for a in paid), key=str)
    if any(field(a, "redeemed") != 100 for a in paid) or lefts != [0, 100, 200, 300, 400]:
        return report("redeem_points", False, "Exactly 5 paid, but their answers changed. Each one says what was redeemed (100) and what is left after it: 400, 300, 200, 100 and 0, as numbers. "
                      f"Yours said left: {', '.join(json.dumps(x) for x in lefts)}. The script gives you the right number back.", '{"redeemed": 100, "left": 400}, then 300, 200, 100, 0', json.dumps(body(paid[0])))
    if few != 409 or few_left != "90":
        return report("redeem_points", False, f"A customer with 90 coins redeemed 100: the answer was {few}, and the balance is {few_left} now. It must be a 409, and still 90 coins. "
                      'Compare the balance with the cost, and as numbers: Redis gives a script text, and as text, "90" is more than "100". tonumber(...) makes a number of it.',
                      "409, and 90 coins left", f"{few}, and {few_left} coins left")
    if other.status_code != 200 or other_left != "750":
        return report("redeem_points", False, f"A customer with 1,000 coins redeemed 250: the answer was {other.status_code}, and the balance is {other_left} now. It must be a 200, and 750 coins. "
                      "The cost comes with each request, in coins: hand it on to the script, and use it there.", "200, and 750 coins left", f"{other.status_code}, and {other_left} coins left")
    told = body(other)
    wrong = difference({k: told[k] for k in ("redeemed", "left") if k in told} if isinstance(told, dict) else told, {"redeemed": 250, "left": 750})
    if wrong:
        return report("redeem_points", False, f"250 of 1,000 coins were taken off, but the answer does not say so. {wrong}", '{"redeemed": 250, "left": 750}', json.dumps(body(other)))
    report("redeem_points", True, "20 redemptions at once: exactly 5 paid, and the balance never went below zero.")


# ---------- chapter 11: locks ----------

def book_once():
    first = random.randint(900_000, 999_000)
    slots = range(first, first + 6)
    try:
        trouble = booking_trouble(*slots)
    finally:
        r.delete(*[f"booking:slot:{n}" for n in slots], *[f"lock:booking:slot:{n}" for n in slots])
    if trouble:
        return report("book_once", False, *trouble)
    report("book_once", True, "30 at once, exactly one booking, everyone else told politely.")


def one_winner(answers, slot, when):
    wins = [a for a in answers if a.status_code == 200]
    if len(wins) != 1:
        return f"30 customers booked slot {slot} {when} and {len(wins) or 'none'} of them {'was' if not wins else 'were'} told it is theirs.", "exactly 1", str(len(wins))
    stored, told = r.get(f"booking:slot:{slot}"), field(wins[0], "booked_for")
    if stored != told:
        return "The slot is stored for someone other than the customer told they won.", str(told), str(stored)
    if any(a.status_code not in (200, 409) for a in answers):
        return "Everyone else must get a 409.", "409", str(sorted({a.status_code for a in answers}))
    return None


def booking_trouble(race, quiet, busy, *waves):
    """Everything that can be wrong with book(), the race first: (message, expected, actual), or None."""
    def book(slot, customer):
        return call("book_once", "POST", f"/book/{slot}?customer={customer}")

    # Thirty at the same moment.
    with Watch() as crowd:
        answers = together(30, lambda i: book(race, f"c{i}"))
    trouble = one_winner(answers, race, "at the same moment")
    if trouble:
        return trouble
    lock, key = f"lock:booking:slot:{race}", f"booking:slot:{race}"
    if not crowd.taken(lock) and crowd.taken(key):
        return ("Your app books the slot itself with SET and NX. That gives one winner too, but the slot is then booked before the rider was checked. "
                f"This task wants the lock {lock} first, and the work under it.", "SET lock:booking:slot:... NX", "SET booking:slot:... NX")
    tries = len(crowd.taken(lock))
    if tries > 30:
        return (f"One winner this time, but your app asked for the lock {tries} times for 30 customers: whoever does not get it waits and tries again. "
                "The task says: told 409 at once.", "one try for each customer", f"{tries} tries for 30 customers")
    trouble = lock_trouble(crowd, lock, longest=2000, needed=60)
    if trouble:
        return f"One winner this time, but there is a mistake waiting. {trouble[0]}", *trouble[1:]

    # One customer alone: now the order of the commands can be read, and no luck is involved.
    lock, key = f"lock:booking:slot:{quiet}", f"booking:slot:{quiet}"
    with Watch() as calm:
        alone = book(quiet, "asha")
    if alone.status_code != 200 or r.get(key) != "asha":
        return f"One customer alone asked for the free slot {quiet}, and did not get it: the answer was {alone.status_code}.", "200, and the slot stored for asha", f"{alone.status_code}, stored for {r.get(key)}"
    steps = calm.story(lock, key)
    after = steps[steps.index("take") + 1:] if "take" in steps else []
    before_write = after[:after.index("write")] if "write" in after else after
    words = {"take": "take the lock", "look": "look at the slot", "write": "book it", "free": "release the lock"}
    did = ", ".join(words[x] for x in steps)
    if "write" not in after or "look" not in before_write:
        return ("One winner this time, but your app looks at the slot before it holds the lock, and not again afterwards. Between that look and the lock, somebody else can finish a booking, "
                "and then the slot is given away twice. Take the lock first, then look, then book.", "take the lock, look at the slot, book it, release the lock", did)
    if "free" in before_write:
        return ("One winner this time, but your app releases the lock before the booking is stored. In between, the next customer sees a free slot. Release it last.",
                "take the lock, look at the slot, book it, release the lock", did)
    if still_there(lock):
        return (f"Slot {quiet} is booked, but its lock is still there after the answer. Nobody can do anything with this slot until the lock runs out. Release it when the work is done.",
                "the lock gone", "still there")

    # The same slot once more: refused, and the refusal must not leave a lock behind.
    with Watch() as second:
        again_ = book(quiet, "asha")
    if again_.status_code != 409:
        return f"Slot {quiet} was booked already, and the next request for it got {again_.status_code}.", "409", str(again_.status_code)
    if still_there(lock):
        return ("A booking that ends early leaves its lock behind: the slot was booked already, your app answered 409, and the lock stayed. A raise leaves the function at once, so a release "
                "further down never runs. Put it into a finally block, which runs in every case.", "the lock gone", "still there")
    tokens = [w[2] for watch, n in ((crowd, race), (calm, quiet), (second, quiet)) for w in watch.taken(f"lock:booking:slot:{n}")]
    double = next((t for t in tokens if tokens.count(t) > 1), None)
    if double is not None:
        return (f'Two different requests used the same value for their lock, "{double[:40]}". Then nobody can tell whose lock it is. Make a fresh random token inside book(), for every request.',
                "a new token for every request", f'"{double[:40]}" twice')

    # Somebody else holds the lock: told no at once, and hands off that lock.
    lock, key = f"lock:booking:slot:{busy}", f"booking:slot:{busy}"
    r.set(lock, "somebody-else", px=8000)
    start = time.monotonic()
    refused = book(busy, "ravi").status_code
    waited = time.monotonic() - start
    if waited > 1.5:
        return f"Somebody else held the lock of slot {busy}, and your app let the customer wait {waited:.1f} s. The task says: told 409 at once.", "409 at once", f"{refused} after {waited:.1f} s"
    if refused != 409 or r.exists(key):
        return f"Somebody else held the lock of slot {busy}, and your app went on all the same.", "409, and nothing booked", f"{refused}, {'booked' if r.exists(key) else 'nothing booked'}"
    if r.get(lock) != "somebody-else":
        return ("A request that did not get the lock removed it all the same, although it belongs to somebody else. Then the next customer walks in while the first one is still booking. "
                "Take the lock before the try, so that finally runs only for the one who holds it.", "the lock untouched", "the lock is gone")

    # Real customers do not arrive in the same instant: thirty of them spread over a tenth of a second, three times.
    for slot in waves:
        answers = together(30, lambda i: (time.sleep(i * 0.004), book(slot, f"c{i}"))[1])
        trouble = one_winner(answers, slot, "within a tenth of a second,")
        if trouble:
            return trouble
    return None


def safe_unlock():
    name = f"report-{random.randint(900_000, 999_999)}"
    key = f"lock:{name}"
    r.set(key, "token-A", ex=30)
    try:
        call("safe_unlock", "POST", f"/locks/{name}/release", json={"token": "token-B"})
        stolen = r.get(key) != "token-A"
        with Watch() as watch:
            call("safe_unlock", "POST", f"/locks/{name}/release", json={"token": "token-A"})
        still = r.exists(key)
    finally:
        r.delete(key)
    if stolen:
        return report("safe_unlock", False, "Releasing with token-B removed a lock that token-A holds.", "the lock stays with token-A", "the lock is gone")
    if still:
        return report("safe_unlock", False, "The real owner (token-A) could not release its own lock.", "the lock released", "the lock is still there")
    if watch.used("GET", "GETEX") and watch.used("DEL", "UNLINK", "GETDEL") and not watch.scripts() and not watch.used("WATCH", "DELEX"):
        return report("safe_unlock", False, "Only the owner's token works, but your app reads the lock with GET and deletes it with a second command. In between, the lock can expire and belong to somebody else. "
                      "Compare and delete in one step.", "one step", "GET, then DEL")
    if book_removes_a_foreign_lock():
        return report("safe_unlock", False, "release_lock() is right now, but book() still removes its lock without looking. Check let the lock of a slow booking change hands, and book() deleted "
                      "it although it belonged to somebody else by then. Use the same script in the finally of book(), with the token you made there.", "the other lock stays", "the other lock is gone")
    report("safe_unlock", True, "Only the owner can release the lock.")


def book_removes_a_foreign_lock():
    """While a booking checks its rider (50 ms), its lock runs out and somebody else takes it. Does the booking remove that one at its end?"""
    slot = random.randint(900_000, 999_999)
    key, lock = f"booking:slot:{slot}", f"lock:booking:slot:{slot}"
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            booking = pool.submit(call, "safe_unlock", "POST", f"/book/{slot}?customer=asha", True)
            while not booking.done() and not r.exists(lock):
                pass
            swapped = not booking.done() and r.set(lock, "somebody-else", xx=True, px=8000)
            booking.result()
        return bool(swapped) and r.get(lock) != "somebody-else"
    finally:
        r.delete(key, lock)


# ---------- chapter 17: capstone ----------

def scan_not_keys():
    want = sum(1 for _ in r.scan_iter(match="session:*", count=1000))
    if want < 30_000:
        return report("scan_not_keys", False, f"Redis holds only {want:,} sessions, and this chapter starts with 30,000. " + again(17))
    before = stats()
    resp = call("scan_not_keys", "GET", "/sessions/active", timeout=20)
    after = stats()
    if resp.status_code != 200:
        return report("scan_not_keys", False, f"GET /sessions/active answered {resp.status_code}.", "200", resp.text[:120])
    if calls(after, "keys") > calls(before, "keys"):
        return report("scan_not_keys", False, "The endpoint still uses KEYS, which blocks Redis for every other client while it walks all keys.", "small steps", "KEYS")
    steps = calls(after, "scan") - calls(before, "scan")
    if steps <= 0:
        return report("scan_not_keys", False, "The endpoint did not walk the keys with SCAN.", "SCAN", "something else")
    got = body(resp)
    trouble = difference({"active": got["active"]} if isinstance(got, dict) and "active" in got else got, {"active": want})
    if trouble:
        why = "SCAN was called once, and one call is one step of the walk: follow the cursor until it is 0." if steps == 1 else f"The count of active sessions is not right. {trouble}"
        return report("scan_not_keys", False, why, json.dumps({"active": want}), json.dumps(got)[:200])
    size = r.dbsize() / steps
    if size > 10_000:
        return report("scan_not_keys", False, f"The endpoint walked {r.dbsize():,} keys in {many(steps, 'step')}. A step of {size:,.0f} keys holds everyone up almost as long as KEYS did. Use steps of about 1000.",
                      "steps of about 1000 keys", many(steps, "step"))
    report("scan_not_keys", True, f"{want:,} sessions counted with SCAN in {steps:,} steps, and other clients were served in between.")


REDIS_TASKS = [measure_latency, measure_redis, first_keys, cups_counter, clean_up, otp_expiry, session_ttl, keep_forever,
               menu_hash, customer_profile, order_queue, unique_visitors, common_customers, top_sellers, orders_stream,
               kitchen_group, reclaim_stuck, slow_key_found, slowlog_config, find_big_key, eviction_policy, aof_on,
               fresh_snapshot, replica_sync, hash_tags, unlink_culprit]
APP_TASKS = [profile_api, bulk_import, price_cache, price_invalidate, hit_counter, savings_report, stampede_lock, jitter_ttl,
             otp_limit, redeem_points, book_once, safe_unlock, scan_not_keys]


def app_up():
    try:
        requests.get(f"{APP}/docs", timeout=(3, 6))  # 6 s: a file that was saved a moment ago is still being loaded
        return True
    except requests.RequestException:
        return False


def listening():
    """uvicorn --reload keeps the port open while app.py cannot be loaded: a request then waits for ever."""
    try:
        socket.create_connection(("workspace", 8000), timeout=2).close()
        return True
    except OSError:
        return False


def loose_lines(tree):
    """Statements outside every function that work as soon as the file is loaded, such as a last line that tries a function out."""
    own = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def calls_own(node):
        return any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in own for c in ast.walk(node))

    for n in tree.body:
        if isinstance(n, ast.Expr) and not isinstance(n.value, ast.Constant):  # a constant alone is a docstring
            yield n
        elif isinstance(n, (ast.For, ast.While, ast.With, ast.Try, ast.Assert, ast.Raise)):
            yield n
        elif isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)) and calls_own(n):
            yield n
        elif isinstance(n, ast.If) and "__name__" not in ast.unparse(n.test):  # uvicorn never runs a __main__ block
            yield n


def file_trouble(task):
    """What in the chapter's app.py stops the app, or None. The file is only read, never run."""
    name = f"{FOLDER[task]}/app.py"
    try:
        with open(f"{FILES}/{name}", encoding="utf-8") as f:
            source = f.read()
    except OSError:
        return f"There is no file {name}: every app chapter keeps its app under that name."
    lines = source.splitlines()

    def shown(n):
        text = lines[n - 1].strip() if 0 < n <= len(lines) else ""
        return f"line {n}, `{text[:90]}{'...' if len(text) > 90 else ''}`" if text else f"line {n}"

    try:
        tree = ast.parse(source)
        compile(tree, name, "exec")
    except SyntaxError as e:
        return f"Python cannot read {name}. It stops at {shown(e.lineno or 0)}: {type(e).__name__}: {e.msg}. Correct it and save the file."
    except ValueError as e:
        return f"Python cannot read {name}: {e}."
    loose = list(loose_lines(tree))
    if loose:
        one = len(loose) == 1
        return (f"In {name}, {' and '.join(shown(n.lineno) for n in loose[:3])} {'stands' if one else 'stand'} outside every function, so "
                f"{'it runs' if one else 'they run'} each time the app starts, and an error there stops the whole app. The last lines in the "
                f"terminal where the app runs show the error. {'If they name this line, repair it or remove it' if one else 'Repair or remove the line they name'}.")
    return None


def why_down(task):
    """The app does not answer: the most exact reason we can give without running anything."""
    trouble = file_trouble(task)
    if not listening():
        return (f"Your app is not running: nothing listens on port 8000. Start it: {start_hint(task)}"
                + (f" (It will not start as it is, though. {trouble})" if trouble else ""))
    if trouble:
        return f"Your app does not answer, because uvicorn could not load it. {trouble}"
    return ("uvicorn is running, but the app does not answer. Look at the terminal where it runs: when app.py cannot be loaded, the last lines "
            f"there name the line and the error. If another chapter's app runs there, stop it with Ctrl+C and start this one: {start_hint(task)}")


def guarded(check):
    """A Redis that refuses writes (chapter 14's incident, chapter 16's slip) must not break every other check."""
    try:
        check()
    except redis.exceptions.ReadOnlyError:
        report(check.__name__, False, READONLY)
    except redis.exceptions.ResponseError as e:
        report(check.__name__, False, OOM if "OOM" in str(e) else f"Redis answered an error: {e}")
    except Crashed as e:
        report(check.__name__, False, str(e))
    except requests.Timeout:
        report(check.__name__, False, "Your app did not answer in time. Does a loop in it wait for something that never comes?")
    except requests.RequestException as e:
        report(check.__name__, False, f"Calling your app failed: {e}")
    except Exception as e:  # every task gets a result line, whatever the answer looked like
        report(check.__name__, False, f"Check could not make sense of what it found ({type(e).__name__}: {e}). Compare your result with the examples of the task, then press Check again.")


for check in REDIS_TASKS:
    if not WANTED or check.__name__ in WANTED:
        guarded(check)
wanted_app = [c for c in APP_TASKS if not WANTED or c.__name__ in WANTED]
if wanted_app:
    if app_up():
        for check in wanted_app:
            trouble = wrong_app(check.__name__)
            if trouble:
                report(check.__name__, False, trouble)
            else:
                guarded(check)
    else:
        for check in wanted_app:
            report(check.__name__, False, why_down(check.__name__))
