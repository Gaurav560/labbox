"""A partner's client that behaves well: on a 429 it waits as long as Retry-After says,
plus a little random time (jitter), and it gives up after 5 tries.
Run it with: python3 client.py"""
import random
import time
import urllib.error
import urllib.request

BASE = "http://lb:8080"
KEY = f"client-{int(time.time())}"
PINS = ["411001", "560001", "110001", "600001", "700001"] * 6  # 30 lookups


def get(pin: str) -> tuple[int, dict]:
    req = urllib.request.Request(f"{BASE}/pin/{pin}", headers={"X-API-Key": KEY})
    try:
        with urllib.request.urlopen(req) as answer:
            return answer.status, dict(answer.headers)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return e.code, dict(e.headers)
        raise SystemExit(f"Pinpoint answered {e.code}: it is not running, or its code fails. In this folder, run: bash run.sh")


start = time.time()
for i, pin in enumerate(PINS, 1):
    for attempt in range(1, 6):
        status, headers = get(pin)
        if status != 429:
            break
        wait = int(headers.get("Retry-After", "1")) + random.uniform(0, 0.5)
        print(f"{time.time() - start:5.2f} s  lookup {i:2}: 429, waiting {wait:.2f} s (try {attempt})")
        time.sleep(wait)
    else:
        print(f"lookup {i}: gave up after 5 tries")
print(f"{time.time() - start:5.2f} s  done: {len(PINS)} lookups")
