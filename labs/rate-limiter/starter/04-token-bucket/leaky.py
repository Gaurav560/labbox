"""A leaky bucket as a queue: requests that come too fast wait in line, and RATE of them are let out each second.
Run it with: python3 leaky.py"""
import asyncio
import time

RATE = 2    # requests let out each second
PLACES = 5  # how many may wait in line; when it is full, a request is refused

_next = 0.0  # the moment when the next request may go out


async def wait_in_line() -> bool:
    """Waits until it is this request's turn. When the line is full, it answers False at once."""
    global _next
    now = time.monotonic()
    my_turn = max(now, _next)
    if my_turn - now > PLACES / RATE:
        return False
    _next = my_turn + 1 / RATE  # the request behind this one goes out half a second later
    await asyncio.sleep(my_turn - now)
    return True


async def request(number: int, start: float) -> None:
    if await wait_in_line():
        print(f"request {number:2}: answered after {time.monotonic() - start:.2f} s")
    else:
        print(f"request {number:2}: refused at once, the line is full")


async def main() -> None:
    start = time.monotonic()
    await asyncio.gather(*(request(n, start) for n in range(1, 13)))  # 12 requests at the same moment


asyncio.run(main())
