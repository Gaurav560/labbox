"""Three lookups that do not need each other: first one after the other, then all at the same time."""
import asyncio
import time


async def ask(station: str, seconds: float) -> str:
    await asyncio.sleep(seconds)
    print(f"  {station} has answered")
    return f"{station}: nothing found"


async def main() -> None:
    print("one after the other")
    start = time.perf_counter()
    airport = await ask("Airport", 0.3)
    central = await ask("Central", 0.5)
    riverside = await ask("Riverside", 0.2)
    print(f"  {time.perf_counter() - start:.2f} s")

    print("all at the same time")
    start = time.perf_counter()
    airport, central, riverside = await asyncio.gather(ask("Airport", 0.3), ask("Central", 0.5), ask("Riverside", 0.2))
    print(f"  {time.perf_counter() - start:.2f} s")
    print(airport, central, riverside, sep="\n")


asyncio.run(main())
