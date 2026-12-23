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


def again(chapter):
    """How to get a chapter's data back. Reset lab would delete the learner's files too."""
    return f"Load this chapter's data again with: basket-data {chapter} (your files stay as they are)."


def many(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def start_hint(task):
    return f"cd /workspace/{FOLDER[task]} && uvicorn app:app --host 0.0.0.0 --port 8000 --reload"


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
            return report("first_keys", False, f"{key} holds something else (capital letters matter).", value, r.get(key))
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
    report("cups_counter", True, "Three orders counted and a dozen eggs off the stock, each in one safe step.")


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
        return report("otp_expiry", False, f"{key} does not exist (or it already expired: store it again).")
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
        return report("session_ttl", False, f"{key} should live for 30 minutes, which is 1800 seconds.{late}", "1800 seconds or a little less", f"{ttl} seconds")
    report("session_ttl", True, f"The session now ends on its own, in {ttl // 60} minutes.")


def keep_forever():
    key = "promo:diwali"
    ttl = r.ttl(key)
    if ttl == -2:
        return report("keep_forever", False, f'{key} is gone: its hour ran out before you saved it. Store it again with SET {key} "{PROMO}" EX 3600, then take the timer off.')
    if r.get(key) != PROMO:
        return report("keep_forever", False, f"The value of {key} changed.", PROMO, r.get(key))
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
        more = f" HDEL catalogue {' '.join(extra)} takes out what does not belong." if extra else ""
        return report("menu_hash", False, f"The catalogue hash has different fields or prices.{more}", json.dumps(want), json.dumps(got))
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
        return report("customer_profile", False, "Asha's profile is not right yet (7 orders, plus the one she just placed). HSET overwrites a wrong field, HDEL removes one.",
                      json.dumps(want), json.dumps(got))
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
    why = {("o3", "o2", "o1"): "All three orders are still waiting. Now take out the oldest one.",
           ("o1", "o2"): "o3 was taken out, the newest order. The orders went in and came out at the same end." + over,
           ("o2", "o1"): "o3 was taken out, the newest order. The oldest one waits at the other end." + over}
    report("order_queue", False, why.get(tuple(got), "The queue should hold the two newest orders, newest first." + over), '["o3", "o2"]', json.dumps(got))


# ---------- chapter 5: sets and sorted sets ----------

def unique_visitors():
    key = "visitors:today"
    if kind(key) == "none":
        return report("unique_visitors", False, "There is no visitors:today set yet.")
    if kind(key) != "set":
        return report("unique_visitors", False, f"{key} is a {kind(key)}, not a set. DEL {key} and start again.", "set", kind(key))
    got = r.smembers(key)
    if got != {"asha", "ravi", "meera"}:
        return report("unique_visitors", False, "The set should hold each of this morning's visitors once. SREM takes a wrong member out.", "asha, meera, ravi", ", ".join(sorted(got)))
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
        return report("common_customers", False, "customers:both should hold exactly the people in both store sets.", ", ".join(sorted(want)), ", ".join(sorted(got)))
    report("common_customers", True, f"{len(want)} customers order from both stores.")


def top_sellers():
    want = [["mangoes", 120.0], ["rice", 80.0], ["dal", 50.0]]
    if kind("sales:today") == "none":
        return report("top_sellers", False, "There is no key named sales:today yet.")
    if kind("sales:today") != "zset":
        return report("top_sellers", False, f"sales:today is a {kind('sales:today')}, not a sorted set. DEL sales:today and start again.", "zset", kind("sales:today"))
    got = [[m, s] for m, s in r.zrange("sales:today", 0, -1, desc=True, withscores=True)]
    if got != want:
        dal = dict(map(tuple, got)).get("dal")
        why = {5.0: "dal has a score of 5: ZADD replaced its 45 instead of adding to it. Put the 45 back, then add 5.",
               45.0: "dal still has 45: its 5 extra packets are missing."}.get(dal, "The scores are not right yet.")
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
        return report("orders_stream", False, "The stream should hold the three orders, oldest first, each with an order and an item field. To start over: DEL orders:stream.",
                      json.dumps(ORDERS), json.dumps(got))
    report("orders_stream", True, "Three orders in the stream, in order, kept even after they are read.")


def kitchen_group():
    key, over = "orders:stream", " To start over: XGROUP DESTROY orders:stream packing."
    if kind(key) != "stream":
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
    if not pending and groups["packing"]["last-delivered-id"] == "0-0":
        why = "The group exists, but nobody has read from it yet."
    elif waiting == ids:
        why = "packer1 has read all three orders. Now acknowledge the first one."
    elif not pending:
        why = "Nothing is pending: either the group was created with $ and never saw the orders, or all of them were acknowledged." + over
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
    carts = [k for k in r.scan_iter(match="*customer:42*", count=1000) if k.endswith(":cart")]
    wishes = [k for k in r.scan_iter(match="*customer:42*", count=1000) if k.endswith(":wishlist")]
    if not carts or not wishes:
        return report("hash_tags", False, "Create customer 42's cart (a hash) and wishlist (a set), with key names that end in :cart and :wishlist.")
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


class WrongApp(Exception):
    """The endpoint is missing: the app of another chapter is running."""


class Crashed(Exception):
    """The learner's code raised an error."""


def call(task, method, path, may_fail=False, **kw):
    resp = requests.request(method, f"{APP}{path}", timeout=kw.pop("timeout", 10), **kw)
    try:
        missing = resp.status_code == 404 and resp.json().get("detail") == "Not Found"
    except ValueError:
        missing = False
    if missing:
        raise WrongApp(f"{method} {path} does not exist in the app on port 8000: is another chapter's app running? "
                       f"Stop it (Ctrl+C) and start this one: {start_hint(task)}")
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

    def taken(self):
        """SET ... NX and SETNX, also from inside a script: "is it free?" and "take it" in one step."""
        return [w for _, w in self.seen if w[0] == "SETNX" or (w[0] == "SET" and "NX" in [x.upper() for x in w[3:]])]


def endless_lock(watch):
    """A lock taken without a lifetime, or None."""
    timed = {w[1] for _, w in watch.seen if w[0] in ("EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT") and len(w) > 1}
    for w in watch.taken():
        if w[1].startswith("lock:") and w[1] not in timed and not {"EX", "PX", "EXAT", "PXAT"} & {x.upper() for x in w[3:]}:
            return w[1]
    return None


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
    if got.json() != want:
        return report("profile_api", False, "The profile is not right (orders must be a number, not text).", json.dumps(want), json.dumps(got.json()))
    if missing.status_code != 404:
        return report("profile_api", False, "A customer that does not exist must get a 404.", "404", str(missing.status_code))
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
    report("bulk_import", True, f"2000 rows in {ms:.0f} ms, and Redis read from the network {many(max(trips, 1), 'time')} instead of 2000.")


# ---------- chapter 7: caching ----------

def price_cache():
    item, key = "atta", "price:atta"
    r.delete(key)  # start cold, so the first call must go to the catalogue
    t0 = time.monotonic()
    first = call("price_cache", "GET", f"/price/{item}")
    cold = time.monotonic() - t0
    t0 = time.monotonic()
    second = call("price_cache", "GET", f"/price/{item}")
    warm = time.monotonic() - t0
    want = {"item": item, "price": 55}
    for resp, which in ((first, "first"), (second, "second")):
        if resp.status_code != 200 or resp.json() != want:
            return report("price_cache", False, f"The {which} call of /price/{item} gave the wrong answer (the price must be a number, on a hit too).", json.dumps(want), f"{resp.status_code} {resp.text[:200]}")
    if warm > 0.7:
        return report("price_cache", False, f"The second call still took {warm:.2f} s, so nothing was read from Redis.", "a few milliseconds", f"{warm:.2f} s")
    if cold < 1.0:
        return report("price_cache", False, "The first call was fast even with an empty cache. Ask the catalogue on a miss.")
    ttl = r.ttl(key)
    if ttl == -2:
        return report("price_cache", False, f"Nothing was stored under {key}.", key, "missing")
    if ttl == -1 or ttl > 60:
        return report("price_cache", False, f"{key} must expire within 60 seconds, so price changes show up.", "60 s or less", "no expiry" if ttl == -1 else f"{ttl} s")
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
    got = after.json().get("price") if after.status_code == 200 else after.status_code
    if got != 50:
        return report("price_invalidate", False, "After a price change, the next read still shows the old price from Redis.", "50", str(got))
    if again_s > 0.7:
        return report("price_invalidate", False, "Prices are not cached at all, so nothing can be stale. Do the cache task first.", "a cached read after the change", f"{again_s:.2f} s")
    if again_.json().get("price") != 50:
        return report("price_invalidate", False, "The first read after the change shows 50, but the read after it, which comes from Redis, answers something else. The task before this one is not right yet.",
                      "50", json.dumps(again_.json().get("price")))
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
        if resp.status_code != 200 or resp.json().get("price") != 40:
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
        return report("hit_counter", False, "Ten reads (one miss, then nine hits) gave different counts.", want, f"{hits or 0} hits, {misses or 0} misses")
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
    got = resp.json()
    want = {"hits": 9, "misses": 1, "hit_rate": 0.9, "seconds_saved": 13.5, "rupees_saved": 0.9}
    for field, value in want.items():
        if field not in got:
            return report("savings_report", False, f"/savings has no {field} field.", json.dumps(want), json.dumps(got))
        if not isinstance(got[field], (int, float)) or abs(got[field] - value) > 0.001:
            return report("savings_report", False, f"After one miss and nine hits, {field} is wrong (a number is wanted, not text).", str(value), json.dumps(got[field]))
    r.delete("stats:price:hits", "stats:price:misses")
    empty = call("savings_report", "GET", "/savings", may_fail=True)
    if empty.status_code != 200 or empty.json().get("hit_rate") != 0:
        return report("savings_report", False, "With no reads yet, /savings must answer a hit_rate of 0, not an error.", "hit_rate 0",
                      f"{empty.status_code} {empty.text[:120]}")
    report("savings_report", True, "Nine hits saved 13.5 seconds of waiting and Rs 0.90. At a million reads a day, that is real money.")


# ---------- chapter 9: the stampede ----------

def stampede_lock():
    item = "paneer"
    r.delete(f"price:{item}", f"lock:price:{item}")
    before = int(r.get("catalogue:calls") or 0)
    with Watch() as watch:
        answers = together(30, lambda i: call("stampede_lock", "GET", f"/price/{item}", timeout=15))
    asked = int(r.get("catalogue:calls") or 0) - before
    metric("catalogue_calls", asked, 2)
    bad = [a for a in answers if a.status_code != 200 or a.json().get("price") != 90]
    if bad:
        return report("stampede_lock", False, f"{len(bad)} of 30 requests did not get the price.", "200 and 90 for all 30", f"{bad[0].status_code} {bad[0].text[:100]}")
    if asked > 2:
        return report("stampede_lock", False, f"30 requests at once on an empty cache made {asked} calls to the slow catalogue.", "1", str(asked))
    if not watch.taken() and not watch.scripts():
        return report("stampede_lock", False, f"It went well this time ({asked} catalogue call{'s' if asked != 1 else ''}), but Redis saw no SET with NX: your app looks at the lock and takes it in separate steps, "
                      "or keeps it in Python, where a second copy of the app cannot see it.", "SET ... NX, one step", "no NX")
    if endless_lock(watch):
        return report("stampede_lock", False, f"{endless_lock(watch)} is taken without a lifetime. If the request that holds it crashes, nobody ever removes it, and every later miss waits in vain.",
                      "a lifetime of a few seconds", "no lifetime")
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
        return report("jitter_ttl", False, "Each lifetime should be between 45 and 60 seconds.", "45 to 60 s", str(ttls))
    if len(set(ttls)) == 1:
        return report("jitter_ttl", False, f"Six prices cached at the same moment all expire after {ttls[0]} s, so they also expire together.",
                      "different lifetimes", str(ttls))
    report("jitter_ttl", True, f"Six prices cached together now expire at different moments ({', '.join(map(str, ttls))} s).")


# ---------- chapter 10: atomic operations ----------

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
    report("otp_limit", True, "Three codes go through, the fourth gets a 429, and the count ends one minute after the first code.")


def redeem_points():
    cid = random.randint(900_000, 999_999)
    key = f"coins:{cid}"
    r.set(key, 500)
    try:
        with Watch() as watch:
            answers = together(20, lambda i: call("redeem_points", "POST", f"/redeem/{cid}?coins=100"))
        codes = [a.status_code for a in answers]
        left = r.get(key)
    finally:
        r.delete(key)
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
    report("redeem_points", True, "20 redemptions at once: exactly 5 paid, and the balance never went below zero.")


# ---------- chapter 11: locks ----------

def book_once():
    slot = random.randint(900_000, 999_999)
    key = f"booking:slot:{slot}"
    try:
        with Watch() as watch:
            answers = together(30, lambda i: call("book_once", "POST", f"/book/{slot}?customer=c{i}"))
        winner = r.get(key)
    finally:
        r.delete(key, f"lock:{key}")
    wins = [a for a in answers if a.status_code == 200]
    if len(wins) != 1:
        return report("book_once", False, f"30 customers booked slot {slot} at the same moment and {len(wins)} were told it is theirs.", "exactly 1", str(len(wins)))
    if winner != wins[0].json().get("booked_for"):
        return report("book_once", False, "The slot is stored for someone other than the customer told they won.", str(wins[0].json().get("booked_for")), str(winner))
    if any(a.status_code not in (200, 409) for a in answers):
        return report("book_once", False, "Everyone else must get a 409.", "409", str(sorted({a.status_code for a in answers})))
    if not watch.taken() and not watch.scripts() and not watch.used("WATCH"):
        return report("book_once", False, "One winner this time, but Redis saw no SET with NX. A lock kept in Python works only inside one copy of the app; take it in Redis, where every copy sees it.", "SET ... NX", "no NX")
    if endless_lock(watch):
        return report("book_once", False, f"{endless_lock(watch)} is taken without a lifetime. If the request that holds it crashes, the slot is blocked for ever.", "a lifetime of 2 seconds", "no lifetime")
    report("book_once", True, "30 at once, exactly one booking, everyone else told politely.")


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
    report("safe_unlock", True, "Only the owner can release the lock.")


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
    if resp.json().get("active") != want:
        why = "SCAN was called once, and one call is one step of the walk: follow the cursor until it is 0." if steps == 1 else "The count of active sessions is wrong."
        return report("scan_not_keys", False, why, str(want), str(resp.json().get("active")))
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
    except (WrongApp, Crashed) as e:
        report(check.__name__, False, str(e))
    except requests.RequestException as e:
        report(check.__name__, False, f"Calling your app failed: {e}")


for check in REDIS_TASKS:
    if not WANTED or check.__name__ in WANTED:
        guarded(check)
wanted_app = [c for c in APP_TASKS if not WANTED or c.__name__ in WANTED]
if wanted_app:
    if app_up():
        for check in wanted_app:
            guarded(check)
    else:
        for check in wanted_app:
            report(check.__name__, False, why_down(check.__name__))
