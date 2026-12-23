"""Chapter 9: a sale starts, and 30 customers open the same item at the same moment.

    python3 stampede.py paneer

It empties the cache for that item, sends 30 requests to your app at once, and counts how many of them
reached the slow catalogue service. Your app must be running on port 8000.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import urlopen

from catalogue import r

try:
    urlopen("http://localhost:8000/docs", timeout=5)
except OSError:
    sys.exit("No answer on port 8000. Is the app running? If it is, the last lines in its terminal say what stops it.")

item = sys.argv[1] if len(sys.argv) > 1 else "paneer"
r.delete(f"price:{item}")
before = int(r.get("catalogue:calls") or 0)


def ask(_):
    try:
        return urlopen(f"http://localhost:8000/price/{item}").status
    except HTTPError as e:
        return e.code


start = time.perf_counter()
with ThreadPoolExecutor(max_workers=30) as pool:
    codes = list(pool.map(ask, range(30)))
seconds = time.perf_counter() - start

calls = int(r.get("catalogue:calls") or 0) - before
print(f"30 requests for {item}: {codes.count(200)} answered in {seconds:.1f} s")
print(f"catalogue calls: {calls}")
if 500 in codes:
    print(f"{codes.count(500)} requests ended in an error (500): the last lines in the app's terminal name the line.")
