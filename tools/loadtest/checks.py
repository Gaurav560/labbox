"""checks.py <port> <learners> <lab> <chapter> : all of them press Check in the same moment. Meanwhile somebody opens a
lesson, the list of labs and a lab."""
import asyncio
import random
import sys
import time
from collections import Counter

import httpx

PORT, N, LAB, CHAPTER = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]


async def main() -> None:
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{PORT}", timeout=900, limits=httpx.Limits(max_connections=400)) as c:
        tag, tokens = random.randint(10**6, 10**7), []
        for i in range(N + 1):
            r = await c.post("/api/auth/signup", json={"username": f"load{tag}{i}", "password": "secret123"})
            r.raise_for_status()
            tokens.append(r.json()["token"])
        c.cookies.clear()

        def me(i: int) -> dict[str, str]:
            return {"Authorization": f"Bearer {tokens[i]}"}

        async def check(i: int) -> tuple[float, str, float]:
            t0 = time.monotonic()
            r = await c.post(f"/api/labs/{LAB}/check", json={"chapter_id": CHAPTER}, headers=me(i))
            waited = time.monotonic() - t0
            if r.status_code != 200:
                return waited, f"HTTP {r.status_code} {r.text[:120]}", 0
            j = r.json()
            return waited, "timed out" if any("Timed out" in x["message"] for x in j["results"]) else "judged", j["duration_ms"] / 1000

        jobs = [asyncio.create_task(check(i)) for i in range(N)]
        await asyncio.sleep(2)
        other = []
        for name, ask_for in (("a lesson", c.get(f"/api/labs/{LAB}/chapters/{CHAPTER}", headers=me(N))),
                              ("the list of labs", c.get("/api/labs", headers=me(N))),
                              ("a lab's machine", c.post("/api/labs/python-basics/workspace/start", headers=me(N)))):
            t0 = time.monotonic()
            r = await ask_for
            other.append(f"{name} {r.status_code} in {time.monotonic() - t0:.2f} s")
        done = await asyncio.gather(*jobs)
        waited, took = sorted(d[0] for d in done), sorted(d[2] for d in done)
        print(f"{N} checks of {LAB} at once: {dict(Counter(d[1] for d in done))}")
        print(f"waited: median {waited[N // 2]:.0f} s, longest {waited[-1]:.0f} s; the check itself: median {took[N // 2]:.1f} s, longest {took[-1]:.1f} s")
        print("meanwhile:", "; ".join(other))


asyncio.run(main())
