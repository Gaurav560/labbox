"""terminals.py <port> <how many> [learners] : opens terminals one after the other; each types a command and waits for its
answer. At the end, with all of them open: how long do a page, a Check and one more command take?"""
import asyncio
import json
import os
import random
import sys
import time

import httpx
import websockets

PORT, N = int(sys.argv[1]), int(sys.argv[2])
PEOPLE = int(sys.argv[3]) if len(sys.argv) > 3 else 4
LAB, CHAPTER = os.environ.get("LAB", "python-basics"), os.environ.get("CHAPTER", "01-functions")
WAIT = float(os.environ.get("WAIT", "12"))


async def ask(ws, word: str) -> float | None:
    t0 = time.monotonic()
    await ws.send(json.dumps({"type": "input", "data": f"echo {word}-$((40+2))\n"}))
    seen = b""
    while time.monotonic() - t0 < WAIT:
        try:
            m = await asyncio.wait_for(ws.recv(), WAIT)
        except asyncio.TimeoutError:
            break
        seen += m if isinstance(m, bytes) else b""
        if f"{word}-42".encode() in seen:
            return time.monotonic() - t0
    return None


async def connected(token: str, seconds: float):
    ws = await asyncio.wait_for(websockets.connect(f"ws://127.0.0.1:{PORT}/ws/terminal/{LAB}?token={token}", open_timeout=WAIT), WAIT + 5)
    while True:
        m = await asyncio.wait_for(ws.recv(), seconds)
        if isinstance(m, str) and "connected" in m:
            return ws
        if isinstance(m, str) and "error" in m:
            raise RuntimeError(m[:200])


async def main() -> None:
    async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{PORT}", timeout=90) as c:
        tag, tokens = random.randint(10**6, 10**7), []
        for i in range(PEOPLE):
            r = await c.post("/api/auth/signup", json={"username": f"load{tag}{i}", "password": "secret123"})
            r.raise_for_status()
            tokens.append(r.json()["token"])
        c.cookies.clear()
        terminals, slow, dead = [], 0, 0
        for i in range(N):
            t0 = time.monotonic()
            try:
                ws = await connected(tokens[i % PEOPLE], 60 if i < PEOPLE else WAIT)  # the first ones start the machines
                terminals.append(ws)
                t = await ask(ws, f"t{i}")
                if t is None:
                    dead += 1
                    print(f"terminal {i + 1}: opened, but typing gets no answer in {WAIT:.0f} s")
                elif t > 2:
                    slow += 1
            except Exception as e:  # noqa: BLE001 - every kind of failure is a result here
                dead += 1
                print(f"terminal {i + 1}: does not open within {time.monotonic() - t0:.0f} s ({type(e).__name__} {str(e)[:120]})")
            if dead >= 3:
                print("three failures: stop here")
                break
        print(f"{len(terminals)} terminals open, {slow} slow, {dead} dead")
        me = {"Authorization": f"Bearer {tokens[0]}"}
        for name, ask_for in (("the list of labs", c.get("/api/labs", headers=me)),
                              ("a lesson", c.get(f"/api/labs/{LAB}/chapters/{CHAPTER}", headers=me)),
                              ("Check", c.post(f"/api/labs/{LAB}/check", json={"chapter_id": CHAPTER}, headers=me))):
            t0 = time.monotonic()
            try:
                r = await asyncio.wait_for(ask_for, 45)
                print(f"{name}: {r.status_code} in {time.monotonic() - t0:.2f} s")
            except Exception as e:  # noqa: BLE001
                print(f"{name}: no answer in {time.monotonic() - t0:.0f} s ({type(e).__name__})")
        times = await asyncio.gather(*(ask(w, f"again{i}") for i, w in enumerate(terminals)))
        good = sorted(t for t in times if t is not None)
        print(f"typing in all {len(terminals)} at once: {len(good)} answer"
              + (f", median {good[len(good) // 2]:.2f} s, slowest {good[-1]:.2f} s" if good else ""))
        await asyncio.gather(*(w.close() for w in terminals), return_exceptions=True)


asyncio.run(main())
