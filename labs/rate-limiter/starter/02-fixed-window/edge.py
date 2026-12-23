"""Sends 6 requests just before a window ends and 6 just after the next one starts,
and prints what got through. Run it with: python3 edge.py"""
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8001"
WINDOW = 4  # the same as in limiter.py


def hit(key: str) -> int:
    req = urllib.request.Request(f"{BASE}/pin/411001", headers={"X-API-Key": key})
    try:
        with urllib.request.urlopen(req) as answer:
            return answer.status
    except urllib.error.HTTPError as e:
        return e.code  # an answer too: 429
    except urllib.error.URLError:
        raise SystemExit("Pinpoint does not answer on port 8001. Start this chapter's app first: bash run.sh in its folder.")


key = f"edge-{int(time.time())}"
edge = (int(time.time() // WINDOW) + 2) * WINDOW  # a window edge, 4 to 8 seconds from now
start = edge - 0.2
time.sleep(start - time.time())
t0 = time.time()
before = [hit(key) for _ in range(6)]
time.sleep(max(0.0, edge + 0.05 - time.time()))
t1 = time.time()
after = [hit(key) for _ in range(6)]
print(f"{t0 - start:5.2f} s  just before the edge  {before}")
print(f"{t1 - start:5.2f} s  just after the edge   {after}")
print(f"{(before + after).count(200)} of 12 went through within {time.time() - t0:.2f} seconds")
