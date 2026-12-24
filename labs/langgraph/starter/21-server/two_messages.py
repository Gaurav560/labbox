"""Chapter 21: a citizen who writes a second message before the first one is answered.

    python two_messages.py enqueue        or interrupt, rollback, reject
"""
import sys
import time

import httpx
from langgraph_sdk import get_sync_client


def human(text: str) -> dict:
    return {"messages": [{"role": "user", "content": text}]}


strategy = sys.argv[1] if len(sys.argv) > 1 else "enqueue"
client = get_sync_client(url="http://127.0.0.1:2024", headers={"Authorization": "Bearer token-of-98220"})
thread_id = client.threads.create()["thread_id"]
start = time.monotonic()

first = client.runs.create(thread_id, "harsh", input=human("Any update on my complaints?"))  # does not wait
time.sleep(0.5)
try:
    client.runs.wait(thread_id, "harsh", input=human("My number is 98220."), multitask_strategy=strategy)
except httpx.HTTPStatusError as e:
    print("the second message was refused:", e.response.status_code, e.response.reason_phrase)
    client.runs.join(thread_id, first["run_id"])

print(f"{time.monotonic() - start:.1f} seconds. The thread:")
for message in client.threads.get_state(thread_id)["values"]["messages"]:
    if message["type"] == "human" or message["type"] == "ai" and message["content"]:
        print(" ", message["type"], "|", " ".join(message["content"].split()))
