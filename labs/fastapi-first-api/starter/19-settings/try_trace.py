"""Where did the time go? FastAPI's own record of one request. Run it: python3 try_trace.py"""
import time
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

parts = InMemorySpanExporter()  # collects every measured part of a request in a list
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(parts))

app = FastAPI(telemetry={"tracer_provider": provider})


def find_desk() -> str:
    time.sleep(0.02)
    return "Riverside"


def print_label() -> None:
    time.sleep(0.05)


@app.get("/items/{item_id}")
def read_item(item_id: int, desk: Annotated[str, Depends(find_desk)], tasks: BackgroundTasks):
    time.sleep(0.1)  # a slow search
    tasks.add_task(print_label)
    return {"id": item_id, "title": "black umbrella", "desk": desk}


TestClient(app).get("/items/1")
for part in sorted(parts.get_finished_spans(), key=lambda part: part.start_time):
    milliseconds = (part.end_time - part.start_time) / 1_000_000
    print(f"{milliseconds:7.1f} ms  {part.name}")
