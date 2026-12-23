"""Chapter 13: run with  python measure.py   while the service runs in another terminal.
Sends the 26 test questions to the service, one by one, and measures its results with chapter 12's functions."""
import time

import httpx

from fieldbook import hit_rate, load_questions, mrr

# One client for all the questions. httpx.get() would make a new one every time, and that alone takes about 20 ms.
service = httpx.Client(base_url="http://localhost:8000", timeout=60)

questions = load_questions()
expected = [q["answers"] for q in questions]
results = []
start = time.perf_counter()
for q in questions:
    try:
        reply = service.get("/search", params={"q": q["question"], "k": 5})
    except httpx.ConnectError:
        raise SystemExit("Nothing answers on port 8000. Start the service in another terminal, then run this again.")
    if reply.status_code != 200:
        raise SystemExit(f"The service answered {reply.status_code}. The reason is in the service's terminal.")
    results.append([hit["id"] for hit in reply.json()["results"]])
ms = (time.perf_counter() - start) / len(questions) * 1000
print(f"{len(questions)} questions, asked over HTTP")
print(f"hit@1 {hit_rate(results, expected, k=1):.0%}   hit@5 {hit_rate(results, expected, k=5):.0%}   "
      f"MRR {mrr(results, expected):.2f}   {ms:.0f} ms a question")
