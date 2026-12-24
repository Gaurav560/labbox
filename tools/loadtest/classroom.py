"""classroom.py <port> <learners> <lab> <chapter> : a whole class opens the same lab in the same moment, as the page does it:
the lab, the chapter, its setup (which starts the machine), the file to show, and a terminal. Meanwhile somebody who is
not in the class opens the list of labs again and again."""
import asyncio
import json
import random
import sys
import time
from collections import Counter

import httpx
import websockets

PORT, N, LAB, CHAPTER = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
LONGEST = 300


async def main() -> None:
    limits = httpx.Limits(max_connections=2000, max_keepalive_connections=0)
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{PORT}", timeout=LONGEST, limits=limits) as c:
        tag, tokens = random.randint(10**6, 10**7), []
        for i in range(N + 1):
            r = await c.post("/api/auth/signup", json={"username": f"load{tag}{i}", "password": "secret123"})
            r.raise_for_status()
            tokens.append(r.json()["token"])
        c.cookies.clear()
        wrong: Counter[str] = Counter()
        page, machine, terminal, other = [], [], [], []

        async def ask(method: str, url: str, i: int, **kw) -> httpx.Response | None:
            try:
                r = await c.request(method, url, headers={"Authorization": f"Bearer {tokens[i]}"}, **kw)
            except httpx.HTTPError as e:
                wrong[f"{method} {url.split('/')[-1]}: {type(e).__name__}"] += 1
                return None
            if r.status_code >= 400:
                wrong[f"{method} {url.split('/')[-1]}: {r.status_code} {r.text[:90]}"] += 1
            return r

        async def shell(i: int, t0: float) -> None:
            try:
                async with websockets.connect(f"ws://127.0.0.1:{PORT}/ws/terminal/{LAB}?token={tokens[i]}", open_timeout=LONGEST) as ws:
                    await ws.send(json.dumps({"type": "input", "data": "echo here-$((40+2))\n"}))
                    seen = b""
                    while b"here-42" not in seen:
                        m = await asyncio.wait_for(ws.recv(), LONGEST)
                        if isinstance(m, str) and "error" in m:
                            raise RuntimeError(m[:120])
                        seen += m if isinstance(m, bytes) else b""
                terminal.append(time.monotonic() - t0)
            except Exception as e:  # noqa: BLE001 - every kind of failure is a result here
                wrong[f"terminal: {type(e).__name__} {str(e)[:120]}"] += 1

        async def learner(i: int, t0: float) -> None:
            base = f"/api/labs/{LAB}"
            await asyncio.gather(ask("GET", base, i), ask("GET", f"{base}/chapters/{CHAPTER}", i))
            page.append(time.monotonic() - t0)

            async def setup() -> None:
                r = await ask("POST", f"{base}/chapters/{CHAPTER}/setup", i)
                if r is not None and r.status_code < 400:
                    machine.append(time.monotonic() - t0)

            await asyncio.gather(setup(), ask("POST", f"{base}/chapters/{CHAPTER}/focus", i, json={}), shell(i, t0))

        async def visitor() -> None:
            while True:
                t = time.monotonic()
                await ask("GET", "/api/labs", N)
                other.append(time.monotonic() - t)
                await asyncio.sleep(0.5)

        walk = asyncio.create_task(visitor())
        t0 = time.monotonic()
        await asyncio.gather(*(learner(i, t0) for i in range(N)))
        walk.cancel()
        print(f"{N} learners open {LAB} at once")
        for name, times in (("the page", page), ("the machine and its setup", machine), ("a terminal that answers", terminal), ("meanwhile, the list of labs for somebody else", other)):
            times.sort()
            print(f"  {name}: {len(times)} times" + (f", median {times[len(times) // 2]:.1f} s, slowest {times[-1]:.1f} s" if times else ""))
        print("  errors:", dict(wrong) or "none")


asyncio.run(main())
