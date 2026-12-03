"""Live checks for the rate limiter course (Pinpoint). They run in the checker image on the learner's lab network and
only talk to the learner's running app (http://workspace:8001 in Part 1, the load balancer http://lb:8080 in Parts 2
and 3) and to the lab's Redis. Every run uses fresh API keys and phone numbers, so earlier traffic never counts.
LABBOX_CHAPTER picks the chapter; without it, every chapter runs."""
import json
import math
import os
import random
import socket
import time
import uuid
from datetime import datetime, timedelta, timezone

import labbox_k6
import redis
import requests

ONE = "http://workspace:8001"  # Part 1: one server
LB = "http://lb:8080"          # Parts 2 and 3: the load balancer in front of two servers
R = redis.Redis(host="redis", decode_responses=True, socket_timeout=5, socket_connect_timeout=3)
INDIA = timezone(timedelta(hours=5, minutes=30))
SECONDS = 3  # length of each load test


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = str(expected), str(actual)
    print("@@RESULT " + json.dumps(r), flush=True)


def fresh(name: str) -> str:
    return f"{name}-{uuid.uuid4().hex[:6]}"


def call(method: str, url: str, key: str | None = None, timeout: float = 5, **kw) -> requests.Response:
    headers = {"X-API-Key": key} if key else {}
    return requests.request(method, url, headers=headers, timeout=timeout, **kw)


def codes(base: str, key: str, n: int, path: str = "/pin/411001") -> list[int]:
    return [call("GET", base + path, key).status_code for _ in range(n)]


def wait_until(offset: float, window: float) -> float:
    """Sleeps until the clock is `offset` seconds into a `window`-second window (the next time that happens, at least
    0.05 s from now). The app and the checker share the machine's clock."""
    now = time.time()
    t = math.floor(now / window) * window + offset
    while t < now + 0.05:
        t += window
    time.sleep(t - time.time())
    return t


def up(base: str, both: bool) -> str | None:
    """None when the app answers; otherwise what to tell the learner."""
    ports = set()
    for _ in range(12):
        try:
            r = requests.get(base + "/health", timeout=2)
            if r.status_code == 200:
                ports.add(str(r.json().get("port")))
            elif both:
                return ("The load balancer reaches only one copy of the app (the other answers "
                        f"{r.status_code}). In this chapter's folder, run: bash run.sh")
        except (requests.RequestException, ValueError):
            pass
        if ports and (not both or len(ports) == 2):
            return None
        time.sleep(0.2)
    if not ports:
        where = "behind the load balancer" if both else "on port 8001"
        return f"Nothing answers {where}. In the terminal, in this chapter's folder, run: bash run.sh"
    return "Only one copy of the app answers behind the load balancer. In this chapter's folder, run: bash run.sh"


# ------------------------------------------------------------------ Part 1: one server, http://workspace:8001

def count_per_key():
    wait_until(0.05, 1)
    alice, bob = fresh("alice"), fresh("bob")
    a = codes(ONE, alice, 8)
    b = codes(ONE, bob, 3)
    odd = [c for c in a + b if c not in (200, 403, 429)]
    if odd:
        return report("count_per_key", False, f"Some answers were {odd[0]}, not 200 or a refusal. Look at /tmp/pinpoint-8001.log.")
    ok = a.count(200)
    if ok == 8:
        return report("count_per_key", False, "One key sent 8 requests in the same second and all 8 went through: allow() lets "
                      "everything pass. Count the key's requests in the current second and allow at most LIMIT.", "5 of 8", "8 of 8")
    if ok != 5:
        hint = " Count the request first, then compare: count <= LIMIT." if ok in (4, 6) else ""
        return report("count_per_key", False, f"{ok} of 8 requests from one key went through in one second; the limit is 5.{hint}",
                      "5 of 8", f"{ok} of 8")
    if b.count(200) < 3:
        return report("count_per_key", False, "A second key was refused after its first request(s): every key needs its own "
                      "count. Make the dict's key include the API key, not only the second.", "3 of 3", f"{b.count(200)} of 3")
    report("count_per_key", True, "5 of 8 went through in one second and the other 3 were refused, while a second key kept "
           "its own count. The flood is stopped before it reaches the database.")


def answer_429():
    wait_until(0.05, 1)
    key = fresh("polite")
    rs = [call("GET", ONE + "/pin/411001", key) for _ in range(7)]
    refused = [r for r in rs if r.status_code != 200]
    if not refused:
        return report("answer_429", False, "Nothing was refused yet: first make count_per_key pass.")
    r = refused[-1]
    if r.status_code == 403:
        return report("answer_429", False, "Refused requests get 403 Forbidden, which tells a partner they may never do "
                      "this. Answer 429 Too Many Requests: it means slow down and try later.", 429, 403)
    if r.status_code != 429:
        return report("answer_429", False, f"Refused requests get {r.status_code}; the code for rate limits is 429.", 429, r.status_code)
    ra = r.headers.get("Retry-After")
    if ra is None:
        return report("answer_429", False, "The 429 has no Retry-After header, so the partner does not know how long to "
                      "wait. Add headers={\"Retry-After\": \"1\"} to the HTTPException.")
    if not ra.strip().isdigit() or not 1 <= int(ra) <= 2:
        return report("answer_429", False, f"Retry-After is {ra!r}: it should be a whole number of seconds, and the limit "
                      "is per second, so 1.", "1", ra)
    try:
        detail = r.json().get("detail")
    except ValueError:
        detail = None
    if not detail:
        return report("answer_429", False, "The 429's body has no detail. Say what happened, like: Too many requests: at "
                      "most 5 a second per API key.")
    report("answer_429", True, f"Refused requests get 429 with Retry-After: {ra} and the reason: {detail!r}. A partner's "
           "code can now tell 'slow down' from 'you may not'.")


def window_any_size():
    key = fresh("win")
    wait_until(0.1, 4)
    first = codes(ONE, key, 4)
    wait_until(1.3, 4)  # 1.2 s later, still the same 4-second window
    second = codes(ONE, key, 4)
    ok = (first + second).count(200)
    if ok == 8:
        return report("window_any_size", False, "8 requests within 2 seconds all went through; the limit is 6 per 4-second "
                      "window. window_number() still counts 1-second windows: divide by WINDOW.", "6 of 8", "8 of 8")
    if ok != 6:
        return report("window_any_size", False, f"{ok} of 8 requests in one 4-second window went through; the limit is 6.",
                      "6 of 8", f"{ok} of 8")
    wait_until(0.1, 4)
    if codes(ONE, key, 1) != [200]:
        return report("window_any_size", False, "In the next window the key was still refused: a new window must start a new count.")
    report("window_any_size", True, "6 of 8 went through in one 4-second window, and the next window started again from 0.")


def retry_after_exact():
    seen = []
    for offset, good in ((0.5, (4,)), (2.4, (2,))):
        key = fresh("ra")
        wait_until(offset, 4)
        rs = [call("GET", ONE + "/pin/411001", key) for _ in range(7)]
        refused = [r for r in rs if r.status_code == 429]
        if not refused:
            return report("retry_after_exact", False, "7 requests in one window were not refused: first make window_any_size pass.")
        ra = refused[-1].headers.get("Retry-After", "")
        seen.append(ra)
        if not ra.isdigit() or int(ra) not in good:
            left = 4 - offset
            return report("retry_after_exact", False, f"Refused {offset:.1f} s into a 4-second window, the answer said "
                          f"Retry-After: {ra}. The window ends about {left:.1f} s later, so it should say {good[0]}: "
                          "the end of the window minus now, rounded UP (rounding down sends the partner back too early).",
                          f"{good[0]}", ra)
    report("retry_after_exact", True, f"Retry-After said {seen[0]}, then {seen[1]}: the seconds left in the window. A client "
           "that waits that long gets through on its first try.")


def sliding_log():
    key = fresh("log")
    t0 = wait_until(3.0, 4)
    first = codes(ONE, key, 6)
    if first.count(200) != 6:
        return report("sliding_log", False, f"A fresh key's first 6 requests: only {first.count(200)} went through; the limit "
                      "is 6 in any 4 seconds.", "6 of 6", f"{first.count(200)} of 6")
    wait_until(0.3, 4)  # 1.3 s later, just after a fixed window boundary
    second = codes(ONE, key, 6).count(200)
    if second == 6:
        return report("sliding_log", False, "6 requests, then 6 more 1.3 seconds later across a window edge: all 12 went "
                      "through. That is the fixed window's edge burst; allow() must look at the last 4 seconds.", "0 of 6", "6 of 6")
    if second != 0:
        return report("sliding_log", False, f"{second} of the second 6 went through, 1.3 s after 6 others: any 4 seconds may "
                      "hold only 6.", "0 of 6", f"{second} of 6")
    time.sleep(max(0, t0 + 4.4 - time.time()))
    if codes(ONE, key, 1) != [200]:
        return report("sliding_log", False, "4.4 seconds after the first 6, the key was still refused: drop times older "
                      "than WINDOW seconds from the log (only the requests you let through belong in it).")
    report("sliding_log", True, "6, then 0 of 6 across the window edge, then through again once the first 6 were 4 seconds "
           "old: never more than 6 in any 4 seconds.")


def sliding_counter():
    key = fresh("search")
    r = call("GET", ONE + "/search", key, params={"q": "pu"})
    if r.status_code == 404:
        return report("sliding_counter", False, "There is no /search: is chapter 3's app running? cd /workspace/03-sliding-window && bash run.sh")
    key = fresh("search")
    wait_until(3.0, 4)
    first = codes(ONE, key, 6, "/search?q=pu").count(200)
    if first != 6:
        return report("sliding_counter", False, f"A fresh key's first 6 searches: {first} went through; the limit is 6.", "6", first)
    wait_until(0.8, 4)  # 20% into the next window: the estimate is 6 x 0.8 = 4.8 before any new search
    second = codes(ONE, key, 5, "/search?q=pu").count(200)
    if second >= 4:
        return report("sliding_counter", False, f"0.8 s into a new window, {second} of 5 searches went through, as if the 6 "
                      "searches 1.8 s earlier hardly counted. Weight the previous window's count by the share of it still "
                      "inside the last 4 seconds, (WINDOW - elapsed) / WINDOW, which is 0.8 here; not the share that has "
                      "passed, and not 0.", "1 or 2 of 5", f"{second} of 5")
    if second == 0:
        return report("sliding_counter", False, "0 of 5 went through 0.8 s into the window. The estimate should be 6 x 0.8 = "
                      "4.8, below 6, so 1 or 2 fit. Is it a sliding log, or does the weight use the elapsed share instead of "
                      "the share left?", "1 or 2 of 5", "0 of 5")
    if second == 3:
        return report("sliding_counter", False, "3 of 5 went through: the estimate should be about 4.8 before them, so at "
                      "most 2 fit.", "1 or 2 of 5", "3 of 5")
    report("sliding_counter", True, f"0.8 s into a new window, {second} of 5 searches fit: 6 x 0.8 = 4.8 from the last window "
           "plus this window's count. Two numbers per key, close to the exact answer.")


def token_bucket():
    key = fresh("tb")
    burst = codes(ONE, key, 12).count(200)
    if burst != 10:
        return report("token_bucket", False, f"A fresh key sent 12 at once and {burst} went through. A full bucket holds "
                      "CAPACITY = 10 tokens, so 10 should.", "10 of 12", f"{burst} of 12")
    time.sleep(1.1)
    after = codes(ONE, key, 4).count(200)
    if after not in (2, 3):
        why = ("Tokens come back at RATE = 2 a second: work out the time since the bucket was last counted." if after == 0
               else "After 1.1 s, about 2 tokens are back (RATE = 2 a second), never more.")
        return report("token_bucket", False, f"1.1 s after the burst, {after} of 4 went through. {why}", "2 of 4", f"{after} of 4")
    quiet = fresh("tb")
    codes(ONE, quiet, 1)  # 9 tokens left
    time.sleep(2.0)       # 4 more arrive, but a bucket never holds more than 10
    burst = codes(ONE, quiet, 14).count(200)
    if burst > 11:
        return report("token_bucket", False, f"A key used 1 token, rested 2 s, then sent 14 at once: {burst} went through. "
                      "A bucket never holds more than CAPACITY tokens: cap the refill with min(CAPACITY, ...).", "10", burst)
    report("token_bucket", True, f"A burst of 10 went through at once, then {after} more 1.1 s later, and a rested bucket "
           "never held more than 10: big bursts allowed, "
           "the average kept at 2 a second.")


def request_cost():
    key = fresh("bulk")
    r = call("POST", ONE + "/pin/bulk", key, json={"pins": ["411001", "560001", "110001", "600001", "700001", "400001", "500001", "302001"]})
    if r.status_code in (404, 405):
        return report("request_cost", False, "There is no POST /pin/bulk: is chapter 4's app running? cd /workspace/04-token-bucket && bash run.sh")
    if r.status_code != 200:
        return report("request_cost", False, f"A fresh key's bulk lookup of 8 got {r.status_code}; a full bucket has 10 "
                      "tokens, enough for 8.", 200, r.status_code)
    r3 = call("POST", ONE + "/pin/bulk", key, json={"pins": ["411001", "560001", "110001"]})
    if r3.status_code == 200:
        return report("request_cost", False, "After a bulk lookup of 8, a bulk of 3 went through at once. 8 lookups should "
                      "cost 8 tokens, leaving 2: pass cost into the bucket.", 429, 200)
    one = call("GET", ONE + "/pin/411001", key).status_code
    if one != 200:
        return report("request_cost", False, "After the bulk of 8, a single lookup was refused, but 2 tokens should be left.", 200, one)
    report("request_cost", True, "8 lookups took 8 tokens, a bulk of 3 waited, and a single lookup still fit: each request "
           "pays for the work it asks for.")


# ------------------------------------------------------------------ Part 2: two servers behind http://lb:8080

PER_KEY = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const okAlice = new Counter("ok_alice"), okBob = new Counter("ok_bob"), sentBob = new Counter("sent_bob"), other = new Counter("other");
export const options = { scenarios: {
  alice: { executor: "constant-arrival-rate", rate: 30, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 15, exec: "alice" },
  bob: { executor: "constant-arrival-rate", rate: 4, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 3, exec: "bob" },
} };
function hit(key) { return http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": key } }).status; }
export function alice() { const s = hit(__ENV.ALICE); if (s === 200) okAlice.add(1); else if (s !== 429) other.add(1); }
export function bob() { sentBob.add(1); const s = hit(__ENV.BOB); if (s === 200) okBob.add(1); else if (s !== 429) other.add(1); }
""".replace("%s", str(SECONDS))

AT_ONCE = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok"), other = new Counter("other");
export const options = { scenarios: { once: { executor: "shared-iterations", vus: Number(__ENV.N), iterations: Number(__ENV.N), maxDuration: "20s" } } };
export default function () {
  const p = __ENV.PINS ? http.post(`${__ENV.TARGET}/pin/bulk`, JSON.stringify({ pins: __ENV.PINS.split(",") }),
                                   { headers: { "X-API-Key": __ENV.KEY, "Content-Type": "application/json" } })
                       : http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": __ENV.KEY } });
  if (p.status === 200) ok.add(1); else if (p.status !== 429) other.add(1);
}
"""

GLOBAL = """
import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok_total"), other = new Counter("other");
export const options = { scenarios: {
  partners: { executor: "constant-arrival-rate", rate: 80, timeUnit: "1s", duration: "%ss", preAllocatedVUs: 40 },
} };
export default function () {
  const key = `${__ENV.PREFIX}-${exec.scenario.iterationInTest %% 10}`;
  const s = http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": key } }).status;
  if (s === 200) ok.add(1); else if (s !== 429) other.add(1);
}
""".replace("%%", "%").replace("%s", str(SECONDS))

ONE_KEY = """
import http from "k6/http";
import { Counter } from "k6/metrics";
http.setResponseCallback(http.expectedStatuses(200, 429));
const ok = new Counter("ok"), other = new Counter("other");
export const options = { scenarios: {
  one: { executor: "constant-arrival-rate", rate: Number(__ENV.RATE), timeUnit: "1s", duration: "%ss", preAllocatedVUs: 40 },
} };
export default function () {
  const s = http.get(`${__ENV.TARGET}/pin/411001`, { headers: { "X-API-Key": __ENV.KEY } }).status;
  if (s === 200) ok.add(1); else if (s !== 429) other.add(1);
}
""".replace("%s", str(SECONDS))


def most_allowed(limit: int) -> float:
    """The most a correct per-second fixed window lets through per second over a SECONDS-long run: the run touches
    SECONDS + 1 counting windows (it rarely starts on a whole second), so up to limit * (SECONDS + 1) / SECONDS."""
    return limit * (SECONDS + 1) / SECONDS


_RUN = {}


def per_key_limit():
    run = uuid.uuid4().hex[:8]
    _RUN["alice"] = f"alice-{run}"
    m = labbox_k6.run(PER_KEY, env={"TARGET": LB, "ALICE": f"alice-{run}", "BOB": f"bob-{run}"})
    c = m["counts"]
    alice = c.get("ok_alice", 0) / SECONDS
    labbox_k6.report_metric("alice_per_second", round(alice, 1), target=10, better="lower")
    labbox_k6.report_metric("p95_ms", m["p95_ms"], target=50, better="lower")
    if c.get("other", 0):
        return report("per_key_limit", False, f"{c['other']} request(s) failed with something other than 200 or 429. Look at /tmp/pinpoint-8001.log and /tmp/pinpoint-8002.log.")
    if alice > most_allowed(10) + 1:  # 14.3; each server counting on its own lets about 20 through
        return report("per_key_limit", False, f"alice sent 30 a second and got {alice:.0f} a second through: each server "
                      "counts on its own, so she gets 10 on each. Count in Redis, where both servers see the same number.",
                      "about 10 a second", f"{alice:.0f} a second")
    if alice < 8:
        return report("per_key_limit", False, f"alice only got {alice:.1f} a second through; the limit is 10.", "about 10 a second", f"{alice:.1f} a second")
    if c.get("ok_bob", 0) < c.get("sent_bob", 0):
        return report("per_key_limit", False, "bob stayed under his limit but was blocked: each key needs its own counter "
                      "(rl:<api key>:<second>).", f"{c.get('sent_bob', 0)} through", f"{c.get('ok_bob', 0)} through")
    if m["p95_ms"] > 50:
        return report("per_key_limit", False, f"The limit works, but p95 latency is {m['p95_ms']:.0f} ms.", "under 50 ms", f"{m['p95_ms']:.0f} ms")
    report("per_key_limit", True, f"alice: {alice:.1f} a second through, bob untouched, p95 {m['p95_ms']:.0f} ms, on both "
           "servers. One count in Redis, shared by every copy of the app.")


def keys_expire():
    alice = _RUN.get("alice")
    if alice is None:
        alice = fresh("alice")
        codes(LB, alice, 12)
    keys = list(R.scan_iter(f"rl:{alice}:*", count=1000))
    if not keys:
        return report("keys_expire", False, "No rl:<api key>:<second> keys in Redis for the test's key: first make "
                      "per_key_limit pass, with counters named rl:<api key>:<second>.")
    forever = [k for k in keys if R.ttl(k) == -1]
    if forever:
        return report("keys_expire", False, f"{len(forever)} of {len(keys)} counters never expire: every second leaves one "
                      "key behind, for ever, for every partner. Give each an EXPIRE of a couple of seconds, in the same "
                      "round trip as the INCR.", "a TTL on every key", f"{len(forever)} without one")
    long = [k for k in keys if R.ttl(k) > 60]
    if long:
        return report("keys_expire", False, f"The counters live {R.ttl(long[0])} seconds, but each is needed for one second. "
                      "An expiry of 2 seconds is plenty.", "2 seconds or so", f"{R.ttl(long[0])} seconds")
    report("keys_expire", True, f"All {len(keys)} counters from the test disappear by themselves within seconds: Redis "
           "keeps only the seconds that still matter.")


def atomic_bucket():
    key = fresh("race")
    m = labbox_k6.run(AT_ONCE, env={"TARGET": LB, "KEY": key, "N": "40"})
    ok, other = m["counts"].get("ok", 0), m["counts"].get("other", 0)
    if other:
        return report("atomic_bucket", False, f"{other} request(s) failed with something other than 200 or 429. Look at "
                      "/tmp/pinpoint-800*.log. TypeError: must be real number, not str means the script's answer (text, like \"0\") was "
                      "used as a number: return float(wait).")
    if ok > 12:
        return report("atomic_bucket", False, f"40 requests for one key arrived at the same moment and {ok} went through; a "
                      "full bucket holds 10. Requests read the same tokens before any wrote them back: let the Lua script "
                      "read, decide and write in one step.", "at most 10 or 11", ok)
    if ok < 8:
        return report("atomic_bucket", False, f"Only {ok} of 40 went through; a fresh bucket holds 10 tokens.", "about 10", ok)
    if R.type(f"bucket:{key}") != "hash":
        return report("atomic_bucket", False, f"No bucket:{key} hash in Redis: call the script with keys=[f\"bucket:{{key}}\"].")
    report("atomic_bucket", True, f"40 requests at the same moment, through two servers: {ok} went through. Redis ran each "
           "bucket update as one step, so no two requests spent the same token.")


def atomic_cost():
    key = fresh("bulk")
    first = call("POST", LB + "/pin/bulk", key, json={"pins": ["411001"] * 10})
    if first.status_code in (404, 405):
        return report("atomic_cost", False, "There is no POST /pin/bulk: is chapter 6's app running? cd /workspace/06-atomic-limits && bash run.sh")
    single = call("GET", LB + "/pin/411001", key).status_code
    if first.status_code == 500 or single == 500:
        return report("atomic_cost", False, "Lookups fail with 500: first make atomic_bucket pass (look at /tmp/pinpoint-800*.log).")
    if first.status_code != 200 or single != 429:
        return report("atomic_cost", False, "A bulk lookup of 10 should take all 10 tokens, so a lookup right after it waits. "
                      f"Got {first.status_code} for the bulk, then {single} for the single lookup. Pass cost to the script.",
                      "200, then 429", f"{first.status_code}, then {single}")
    key = fresh("bulk")
    m = labbox_k6.run(AT_ONCE, env={"TARGET": LB, "KEY": key, "N": "10", "PINS": "411001,560001,110001,600001,700001"})
    ok = m["counts"].get("ok", 0)
    if ok > 2:
        return report("atomic_cost", False, f"10 bulk lookups of 5 arrived at once and {ok} went through: {ok * 5} lookups from "
                      "a bucket of 10 tokens. Take the whole cost inside the script.", "2", ok)
    if ok < 2:
        return report("atomic_cost", False, f"Only {ok} of 10 bulk lookups of 5 went through; a full bucket pays for 2.", "2", ok)
    report("atomic_cost", True, "10 bulk lookups of 5 at once: exactly 2 went through, 10 tokens' worth. Cost and tokens "
           "are settled in the same atomic step.")


def global_limit():
    time.sleep(1.2)  # a full shared bucket
    m = labbox_k6.run(GLOBAL, env={"TARGET": LB, "PREFIX": fresh("p")})
    total = m["counts"].get("ok_total", 0) / SECONDS
    labbox_k6.report_metric("total_per_second", round(total, 1), target=50, better="lower")
    if m["counts"].get("other", 0):
        return report("global_limit", False, f"{m['counts']['other']} request(s) failed with something other than 200 or 429.")
    if total > 74:  # everyone's bucket: 50 at once, then 50 a second, about 67 a second over 3 seconds; none lets 80 through
        return report("global_limit", False, f"10 partners together sent 80 a second and {total:.0f} a second got through. "
                      "Each stayed under its own limit; add everyone's bucket, bucket:all, to the same script.",
                      "about 50 to 67 a second", f"{total:.0f} a second")
    if total < 40:
        return report("global_limit", False, f"Only {total:.0f} a second got through; everyone's bucket allows 50.",
                      "about 50 to 67 a second", f"{total:.0f} a second")
    report("global_limit", True, f"80 a second came in from 10 partners, {total:.0f} a second got through: a full shared "
           "bucket of 50, then 50 a second. The database is safe.")


def plan_limits():
    time.sleep(1.2)
    pro, free = fresh("pro"), fresh("free")
    R.set(f"plan:{pro}", "pro", ex=120)
    m = labbox_k6.run(ONE_KEY, env={"TARGET": LB, "KEY": pro, "RATE": "60"})
    pro_rate = m["counts"].get("ok", 0) / SECONDS
    time.sleep(1.2)
    m = labbox_k6.run(ONE_KEY, env={"TARGET": LB, "KEY": free, "RATE": "20"})
    free_rate = m["counts"].get("ok", 0) / SECONDS
    if pro_rate <= 15:
        return report("plan_limits", False, f"A pro key (plan:<key> = pro in Redis) got only {pro_rate:.0f} a second, a free "
                      "key's share. Look the plan up with plan_of() and use its capacity and rate.", "about 40 a second", f"{pro_rate:.0f}")
    if pro_rate > 46:
        return report("plan_limits", False, f"A pro key sending 60 a second got {pro_rate:.0f} through; the pro plan allows "
                      "30 at once, then 30 a second.", "about 40 a second", f"{pro_rate:.0f}")
    if free_rate > 15:
        return report("plan_limits", False, f"A free key got {free_rate:.0f} a second through; the free plan allows 10 at once, "
                      "then 10 a second.", "about 13 a second", f"{free_rate:.0f}")
    report("plan_limits", True, f"Over 3 seconds, pro: {pro_rate:.0f} a second, free: {free_rate:.0f} a second (each a full "
           "bucket, then its plan's rate). Partners get what they pay for.")


# ------------------------------------------------------------------ Part 3: in production

def next_midnight(tz) -> int:
    now = datetime.now(tz)
    return int((now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())


def ratelimit_headers():
    key = fresh("hdr")
    seen = []
    for _ in range(3):
        r = call("GET", LB + "/pin/411001", key)
        seen.append(r)
        time.sleep(0.15)
    h = seen[0].headers
    if "X-RateLimit-Limit" not in h:
        return report("ratelimit_headers", False, "A lookup's answer has no X-RateLimit-Limit header: partners cannot see their "
                      "quota. Add X-RateLimit-Limit, X-RateLimit-Remaining and X-RateLimit-Reset.")
    lim = [r.headers.get("X-RateLimit-Limit") for r in seen]
    rem = [r.headers.get("X-RateLimit-Remaining") for r in seen]
    if lim[0] != "1000":
        return report("ratelimit_headers", False, f"X-RateLimit-Limit says {lim[0]}; it is the daily quota of a free key: 1000.", "1000", lim[0])
    if rem != ["999", "998", "997"]:
        return report("ratelimit_headers", False, f"Three lookups from a fresh key said X-RateLimit-Remaining {', '.join(map(str, rem))}: "
                      "the lookups left today after each one.", "999, 998, 997", ", ".join(map(str, rem)))
    reset, want = h.get("X-RateLimit-Reset", ""), next_midnight(INDIA)
    if not reset.isdigit() or abs(int(reset) - want) > 2:
        hint = ""
        if reset.isdigit() and abs(int(reset) - next_midnight(timezone.utc)) <= 2:
            hint = " That is midnight in UTC, 5 h 30 min after India's."
        elif reset.isdigit() and int(reset) < 10**9:
            hint = " It should be a Unix time (seconds since 1970), not seconds from now."
        return report("ratelimit_headers", False, f"X-RateLimit-Reset is {reset!r}; it should be the next midnight in India as a "
                      f"Unix time, {want}.{hint}", want, reset)
    refused = [r for r in (call("GET", LB + "/pin/411001", key) for _ in range(14)) if r.status_code == 429]
    if refused and "X-RateLimit-Remaining" not in refused[0].headers:
        return report("ratelimit_headers", False, "A 429 for too many requests a second has no X-RateLimit headers. Send them "
                      "on refusals too: that is when a partner needs them most.")
    report("ratelimit_headers", True, "Every answer says the daily quota (1000), what is left (999, 998, 997) and when it "
           "renews (midnight in India), on 429s too. Partners can pace themselves.")


def daily_quota():
    key = fresh("trial")
    R.set(f"plan:{key}", "trial", ex=300)
    got = []
    for _ in range(24):
        got.append(call("GET", LB + "/pin/411001", key))
        time.sleep(0.13)  # under 10 a second, so only the daily quota can refuse
    ok = [r.status_code for r in got].count(200)
    if ok == 24:
        return report("daily_quota", False, "A trial key (20 lookups a day) made 24 and all went through: use_quota() never "
                      "refuses. Count today's lookups with INCRBY and return -1 once they pass the plan's daily number.",
                      "20 of 24", "24 of 24")
    if ok != 20:
        return report("daily_quota", False, f"A trial key (20 lookups a day) got {ok} of 24 through.", "20 of 24", f"{ok} of 24")
    last = got[-1]
    ra = last.headers.get("Retry-After", "")
    want = next_midnight(INDIA) - time.time()
    if not ra.isdigit() or abs(int(ra) - want) > 5:
        hint = " That is how long until midnight in UTC; Pinpoint's days end at midnight in India." if ra.isdigit() and \
            abs(int(ra) - (next_midnight(timezone.utc) - time.time())) <= 5 else ""
        return report("daily_quota", False, f"Refused for the day, the answer says Retry-After: {ra or 'nothing'}. The quota "
                      f"renews at midnight in India, {int(want)} seconds from now.{hint}", int(want), ra)
    name = f"quota:{key}:{datetime.now(INDIA):%Y-%m-%d}"
    ttl = R.ttl(name)
    if ttl == -2:
        return report("daily_quota", False, f"No {name} key in Redis: count under quota_key(key).")
    if ttl == -1:
        return report("daily_quota", False, f"{name} never expires: every key and every day would leave one behind. Let it "
                      "expire after today ends in India (EXPIREAT next_midnight()).")
    report("daily_quota", True, f"20 of 24 went through, then Retry-After: {ra}, the seconds until midnight in India, and "
           "the day's counter will vanish by itself after that.")


def my_address() -> str:
    s = socket.create_connection(("lb", 8080), timeout=3)
    try:
        return s.getsockname()[0]
    finally:
        s.close()


def phone() -> str:
    return "+919" + "".join(random.choice("0123456789") for _ in range(9))


def sent_to(numbers: set[str]) -> int:
    return sum(1 for m in R.lrange("sms:outbox", -2000, -1) if json.loads(m).get("to") in numbers)


def clear_ip_counts():
    for k in R.scan_iter("otp:ip:*", count=1000):
        R.delete(k)


def otp_per_phone():
    clear_ip_counts()
    number = phone()
    rs = [call("POST", LB + "/otp", json={"phone": number}) for _ in range(5)]
    st = [r.status_code for r in rs]
    if any(s not in (200, 429) for s in st):
        return report("otp_per_phone", False, f"POST /otp answered {st}. Look at /tmp/pinpoint-800*.log.")
    sent = sent_to({number})
    if sent == 5:
        return report("otp_per_phone", False, "5 sign-in codes went to one phone number in a few seconds, 5 paid messages. "
                      "Allow at most 3 per number in 10 minutes.", "3 sent, 2 refused", "5 sent")
    if sent != 3 or st.count(429) != 2:
        return report("otp_per_phone", False, f"Of 5 requests for one number, {sent} codes were sent and {st.count(429)} refused.",
                      "3 sent, 2 refused with 429", f"{sent} sent, {st.count(429)} refused")
    ttl = R.ttl(f"otp:phone:{number}")
    if ttl == -2:
        return report("otp_per_phone", False, f"No otp:phone:{number} key in Redis: count each number under otp:phone:<number>.")
    if ttl == -1 or ttl > 700:
        return report("otp_per_phone", False, f"otp:phone:{number} never expires (or lives far longer than 10 minutes): give it "
                      "an expiry as long as the window.")
    report("otp_per_phone", True, "5 requests for one number: 3 codes sent, 2 refused with 429, and the count vanishes after "
           "10 minutes. Nobody can bury one phone in paid messages.")


def otp_per_ip():
    clear_ip_counts()
    numbers = [phone() for _ in range(13)]
    st = [call("POST", LB + "/otp", json={"phone": n}).status_code for n in numbers]
    sent = sent_to(set(numbers))
    if sent > 10:
        return report("otp_per_ip", False, f"One address asked for codes for 13 different numbers and {sent} were sent: that is "
                      "SMS pumping. Allow at most 10 per address in 10 minutes.", "10 sent", f"{sent} sent")
    if sent < 10:
        return report("otp_per_ip", False, f"Only {sent} of 13 codes were sent from one address; 10 should be.", "10 sent", f"{sent} sent")
    mine = my_address()
    if not R.exists(f"otp:ip:{mine}"):
        found = [k for k in R.scan_iter("otp:ip:*", count=1000)]
        if found:
            return report("otp_per_ip", False, f"The address counted is {found[0].split(':', 2)[2]}, but this visitor came from "
                          f"{mine}. That is the load balancer's address, the same for every visitor: one person's codes would "
                          "use up everyone's. Read X-Forwarded-For, which the load balancer sets.")
        return report("otp_per_ip", False, "No otp:ip:<address> key in Redis: count each address under otp:ip:<address>.")
    report("otp_per_ip", True, f"13 numbers from one address: 10 codes sent, then 429, counted under otp:ip:{mine}, the "
           "visitor's real address from the load balancer.")


def redis_paused():
    """Pauses Redis for 2.5 s and asks for a lookup and a code meanwhile (once for both tasks)."""
    if "paused" in _RUN:
        return _RUN["paused"]
    key, number = fresh("calm"), phone()
    call("GET", LB + "/pin/411001", key)  # connections ready while Redis is fine
    R.execute_command("CLIENT", "PAUSE", 2500, "ALL")
    t_end = time.time() + 2.5
    out = {}
    for name, method, path, body in (("pin", "GET", "/pin/411001", None), ("otp", "POST", "/otp", {"phone": number})):
        t0 = time.time()
        try:
            r = call(method, LB + path, fresh("calm") if name == "pin" else None, timeout=2.0, json=body)
            out[name] = (r.status_code, time.time() - t0, r)
        except requests.RequestException:
            out[name] = (None, time.time() - t0, None)
    time.sleep(max(0, t_end - time.time()) + 0.6)  # Redis answers again; anything queued has run
    out["sent"] = sent_to({number})
    _RUN["paused"] = out
    return out


def fail_open():
    out = redis_paused()
    status, secs, r = out["pin"]
    if status is None:
        return report("fail_open", False, "With Redis not answering, a lookup waited more than 2 seconds: the app waits for "
                      "Redis for ever. Give the Redis client a socket_timeout of a fraction of a second.", "200 within 1 s", "no answer in 2 s")
    if status == 500:
        return report("fail_open", False, f"With Redis not answering, a lookup got 500 after {secs:.2f} s. The timeout works; "
                      "now catch redis.RedisError in guard() and let the lookup through.", 200, 500)
    if status != 200:
        return report("fail_open", False, f"With Redis not answering, a lookup got {status}. Lookups should fail open: served.", 200, status)
    if secs > 1.0:
        return report("fail_open", False, f"With Redis not answering, the lookup took {secs:.2f} s. A shorter timeout keeps "
                      "Pinpoint fast while Redis is in trouble.", "under 1 s", f"{secs:.2f} s")
    report("fail_open", True, f"Redis stopped answering for 2.5 s and a lookup still got 200 in {secs:.2f} s. A broken limiter "
           "must not take the whole API down.")


def fail_closed():
    out = redis_paused()
    status, secs, r = out["otp"]
    sent = out["sent"]
    if status is None:
        return report("fail_closed", False, "With Redis not answering, POST /otp waited more than 2 seconds. Set the Redis "
                      "client's socket_timeout first (task fail_open).")
    if sent:
        return report("fail_closed", False, f"With Redis not answering, a sign-in code was still sent (answer {status}): the "
                      "limits were never checked, and every unchecked SMS costs money. Answer 503 instead.", "0 sent", f"{sent} sent")
    if status != 503:
        return report("fail_closed", False, f"With Redis not answering, POST /otp got {status}. Fail closed with 503 Service "
                      "Unavailable and a Retry-After, so the visitor knows to try again.", 503, status)
    if "Retry-After" not in r.headers:
        return report("fail_closed", False, "The 503 has no Retry-After header: say how long to wait (60 seconds is fine).")
    report("fail_closed", True, f"With Redis down, POST /otp answered 503 in {secs:.2f} s and sent nothing. Lookups fail "
           "open, paid messages fail closed: each choice follows what a mistake would cost.")


CHAPTERS = {
    "why-limits": (ONE, False, [count_per_key, answer_429]),
    "fixed-window": (ONE, False, [window_any_size, retry_after_exact]),
    "sliding-window": (ONE, False, [sliding_log, sliding_counter]),
    "token-bucket": (ONE, False, [token_bucket, request_cost]),
    "01-shared-limit": (LB, True, [per_key_limit, keys_expire]),
    "atomic-limits": (LB, True, [atomic_bucket, atomic_cost]),
    "02-global-limit": (LB, True, [global_limit, plan_limits]),
    "quotas-and-headers": (LB, True, [ratelimit_headers, daily_quota]),
    "one-time-codes": (LB, True, [otp_per_phone, otp_per_ip]),
    "redis-down": (LB, True, [fail_open, fail_closed]),
}

chapter = os.environ.get("LABBOX_CHAPTER", "")
for cid, (base, both, checks) in CHAPTERS.items():
    if chapter and cid != chapter:
        continue
    _RUN.clear()
    problem = up(base, both)
    for check in checks:
        if problem:
            report(check.__name__, False, problem)
            continue
        try:
            check()
        except labbox_k6.LoadTestError as e:
            report(check.__name__, False, f"The load test could not run: {e}")
        except redis.RedisError as e:
            report(check.__name__, False, f"The check could not reach the lab's Redis ({e}). Is the lab machine running?")
        except requests.RequestException as e:
            report(check.__name__, False, f"A request to the app failed: {e}. Look at /tmp/pinpoint-8001.log.")
