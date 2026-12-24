"""A small app of its own, with a doorman: a middleware that gives every request a number."""
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

app = FastAPI()
seen = []


@app.middleware("http")
async def doorman(request: Request, call_next):
    seen.append(request.url.path)
    number = len(seen)
    print(f"{number} in:  {request.method} {request.url.path}")
    response = await call_next(request)
    print(f"{number} out: {response.status_code}")
    response.headers["X-Request-Number"] = str(number)
    return response


@app.get("/lines")
def lines():
    print("  the route runs")
    return ["blue", "red"]


client = TestClient(app)
for path in ("/lines", "/no-such-page"):
    answer = client.get(path)
    print("  the client got", answer.status_code, "and X-Request-Number:", answer.headers["X-Request-Number"])
