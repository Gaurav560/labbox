"""The hardest test for a sliding limiter: 6 requests at the very end of a window, and then one more try every 40
milliseconds. It prints when each request got through, in seconds from the first one.
Run it with: python3 worst_case.py search   (or: python3 worst_case.py pin)"""
import sys
import time
import urllib.error
import urllib.request

WINDOW = 4  # the same as in limiter.py
PATHS = {"search": "/search?q=pu", "pin": "/pin/411001"}

if len(sys.argv) != 2 or sys.argv[1] not in PATHS:
    raise SystemExit("Say which limiter to test: python3 worst_case.py search   or: python3 worst_case.py pin")
url = "http://localhost:8001" + PATHS[sys.argv[1]]
key = f"worst-{int(time.time())}"


def goes_through() -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"X-API-Key": key})):
            return True
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return False
        raise SystemExit(f"Pinpoint answered {e.code}. Is it this chapter's app? Start it in its folder: bash run.sh. If it is, the "
                         "end of its log says what is wrong: tail -n 5 /tmp/pinpoint-8001.log")
    except urllib.error.URLError:
        raise SystemExit("Pinpoint does not answer on port 8001. Start this chapter's app first: bash run.sh in its folder.")


edge = (time.time() // WINDOW + 2) * WINDOW  # a window edge, 4 to 8 seconds from now
time.sleep(edge - 0.35 - time.time())
start, tries, through = time.time(), 0, []
while time.time() - start < WINDOW:
    sent = time.time()
    tries += 1
    if goes_through():
        through.append(f"{sent - start:.2f}")
    if tries >= 6:
        time.sleep(max(0, sent + 0.04 - time.time()))
print(f"{len(through)} of {tries} tries got through within {WINDOW} seconds, at:")
print(*through)
