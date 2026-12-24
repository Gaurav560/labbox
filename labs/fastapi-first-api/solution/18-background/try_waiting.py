"""A small app of its own, to try out waiting. Start it instead of main.py, and send it requests with curl."""
import asyncio
import time

from fastapi import BackgroundTasks, FastAPI

app = FastAPI()


def print_label(item_id: int) -> None:
    """The label printer at the desk is old: one label takes two seconds."""
    time.sleep(2)
    print(f"label for item {item_id} printed", flush=True)


@app.post("/labels/{item_id}")
def order_label(item_id: int, background_tasks: BackgroundTasks):
    background_tasks.add_task(print_label, item_id)
    return {"item_id": item_id, "label": "ordered"}


@app.get("/awaits")
async def awaits():
    await asyncio.sleep(1)
    return "done"


@app.get("/blocks")
async def blocks():
    time.sleep(1)
    return "done"


@app.get("/thread")
def in_a_thread():
    time.sleep(1)
    return "done"
