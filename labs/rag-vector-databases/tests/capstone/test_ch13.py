import traceback

import r

HITS = [{"id": "R-0410", "title": "Patrol report R-0410", "text": "A leopard was seen near the school.", "kind": "report", "zone": "buffer", "rerank": 5.4321},
        {"id": "FM-4.3", "title": "Leopards near villages", "text": "Keep people back.", "kind": "manual", "zone": "all", "rerank": -1.236}]


def test_search_endpoint():
    def check():
        from fastapi.testclient import TestClient
        import app
        calls = []
        q, found = "leopard in a village", [HITS]
        app.find = lambda q, kind=None, zone=None, k=5: calls.append({"q": q, "kind": kind, "zone": zone, "k": k}) or [dict(h) for h in found[0]]
        web = TestClient(app.app)
        address = "/search?q=leopard+in+a+village&kind=report&zone=buffer&k=2"
        res = web.get(address)
        if res.status_code != 200:
            return r.failed("search_endpoint", f"GET {address} answered {res.status_code}. Leave the first line of the function as it was: FastAPI reads the inputs from it.",
                            200, f"{res.status_code} {res.text[:200]}")
        if not calls:
            return r.failed("search_endpoint", "Your endpoint did not call find(). It does the searching, with the filters.")
        want = {"q": q, "kind": "report", "zone": "buffer", "k": 2}
        if calls[0] != want:
            wrong = " and ".join(name for name in want if calls[0][name] != want[name])
            return r.failed("search_endpoint", f"The request asked for kind=report, zone=buffer and k=2, but find() got something else for {wrong}. "
                            "All four inputs have to reach find().", want, calls[0])
        got = res.json()
        if isinstance(got, str) and got.lstrip().startswith("{"):
            return r.failed("search_endpoint", "Return the dict itself, not a text made from it: FastAPI turns the dict into JSON.", "a dict", f"a text: {got[:80]}")
        if not isinstance(got, dict) or set(got) != {"query", "results"}:
            return r.failed("search_endpoint", "The answer is one dict with exactly two keys, \"query\" and \"results\".", "the keys query and results",
                            "the keys " + " and ".join(got) if isinstance(got, dict) else None if got is None else f"a {type(got).__name__}: {str(got)[:80]}")
        if got["query"] != q:
            return r.failed("search_endpoint", "\"query\" holds the question, just as it came in.", q, got["query"])
        rows = got["results"]
        if not isinstance(rows, list) or len(rows) != len(HITS) or not all(isinstance(row, dict) for row in rows):
            return r.failed("search_endpoint", "\"results\" is a list with one small dict for every chunk that find() returned (here 2).", "a list of 2 dicts", str(rows)[:150])
        for hit, row in zip(HITS, rows):
            if "text" in row:
                return r.failed("search_endpoint", "The full text of the chunks goes out too, and the dashboard does not show it. Send only the id, the title and the score.",
                                "the keys id, title, score", "the keys " + ", ".join(row))
            if set(row) != {"id", "title", "score"}:
                return r.failed("search_endpoint", "Every result has exactly three keys: id, title and score. (The chunk calls its score \"rerank\"; in the answer it is \"score\".)",
                                "the keys id, title, score", "the keys " + ", ".join(row))
            if (row["id"], row["title"]) != (hit["id"], hit["title"]):
                return r.failed("search_endpoint", "Send the chunks in the order in which find() returned them, each with its own id and title.", f"{hit['id']}, {hit['title']}", f"{row['id']}, {row['title']}")
            if row["score"] == hit["rerank"]:
                return r.failed("search_endpoint", "The score is right, but it is not rounded to 2 places.", round(hit["rerank"], 2), row["score"])
            if row["score"] != round(hit["rerank"], 2):
                return r.failed("search_endpoint", "The score is the chunk's \"rerank\" value, as a number, rounded to 2 places.", round(hit["rerank"], 2), repr(row["score"]))
        found[0] = []
        res = web.get("/search?q=fire")
        want = {"q": "fire", "kind": None, "zone": None, "k": 5}
        if calls[-1] != want:
            return r.failed("search_endpoint", "GET /search?q=fire has no filters and no k, so find() should get None for both filters and 5 for k. Pass on what the request says, not a fixed value.", want, calls[-1])
        if res.json() != {"query": "fire", "results": []}:
            return r.failed("search_endpoint", "When find() returns nothing, \"results\" is an empty list.", {"query": "fire", "results": []}, res.json())
        r.passed("search_endpoint", "GET /search: filters, two-stage retrieval and scores, as JSON any client can use.")
    r.task("search_endpoint", check)


def test_ask_endpoint(fake):
    def check():
        from fastapi.testclient import TestClient
        import app
        import fieldbook as fb
        getattr(app.client, "cache_clear", lambda: None)()
        calls, found = [], [HITS]
        asked = []
        app.find = lambda q, kind=None, zone=None, k=5: asked.append(k) or calls.append((q, kind, zone)) or [dict(h) for h in found[0]]
        fake.script = lambda body: "Keep people back and call Vanrai Base [1]."
        q = "A leopard is in the village. What do we do?"
        web = TestClient(app.app)
        try:
            res = web.post("/ask", json={"question": q})
        except (AttributeError, KeyError, TypeError) as e:
            last = traceback.extract_tb(e.__traceback__)[-1]
            if last.filename.endswith("/fieldbook.py") and str(e) == "'rerank'":
                return r.failed("ask_endpoint", "answer() looks at the score of the best source, and yours have no \"rerank\" score. Give it the chunks just as find() returned them, not the short results of /search and not all the chunks of the index.",
                                "the chunks that find() returned", "chunks without \"rerank\"")
            if last.filename.endswith("/fieldbook.py"):
                return r.failed("ask_endpoint", f"answer() stopped with {type(e).__name__}: {e}. It wants three things, in this order: the text of the question, the chunks that find() returned, "
                                "and a model client. client is a function here, so it needs its brackets: client().")
            if "'Question' object" in str(e):
                return r.failed("ask_endpoint", f"Your endpoint stopped with {type(e).__name__}: {e}. body is an object, not a dict: its text is body.question.")
            raise
        if res.status_code != 200:
            return r.failed("ask_endpoint", f"POST /ask with a question in the body answered {res.status_code}. Leave the first line of the function as it was: FastAPI reads the body from it.",
                            200, f"{res.status_code} {res.text[:200]}")
        if not calls:
            return r.failed("ask_endpoint", "Your endpoint did not call find(). The answer has to come from the chunks that it finds for this question.")
        if not isinstance(calls[0][0], str):
            return r.failed("ask_endpoint", "find() got the whole request (body) and not the text of the question. With the real search, every question would end in a 500. The text is body.question.", repr(q), repr(calls[0][0]))
        if calls[0] != (q, None, None):
            return r.failed("ask_endpoint", "find() should get the question exactly as the phone sent it, and no filters.", (q, None, None), calls[0])
        if isinstance(asked[0], int) and asked[0] < 5:
            return r.failed("ask_endpoint", f"find() was asked for {asked[0]} chunk{'' if asked[0] == 1 else 's'} only. Leave k as it is. Chapter 12 measured it: the first chunk is a right one for 88% of the questions, and among the first five "
                            "there is one for all of them.", "k=5", f"k={asked[0]}")
        got = res.json()
        if len(fake.chat_requests) != 1:
            return r.failed("ask_endpoint", "For a question with good chunks, answer() calls the model once. Call answer() once and return what it gives you.", "1 call to the model", f"{len(fake.chat_requests)} calls; the endpoint returned {str(got)[:120]}")
        sent = fake.chat_requests[0]["messages"][-1]["content"]
        if not sent.rstrip().endswith("Question: " + q):
            if "question=" in sent:
                return r.failed("ask_endpoint", "answer() got the whole request (body) and not the text of the question, so the model reads question='...'. The text is body.question.", "Question: " + q, sent.rstrip()[-80:])
            return r.failed("ask_endpoint", "The model should read the question that the phone sent, below the sources.", "Question: " + q, sent.rstrip()[-80:])
        if "[1] R-0410" not in sent or "[2] FM-4.3" not in sent:
            return r.failed("ask_endpoint", "The model should read all the chunks that find() returned, in their order.", "[1] R-0410 and [2] FM-4.3", sent[:120])
        want = {"answer": "Keep people back and call Vanrai Base [1].", "sources": ["R-0410", "FM-4.3"]}
        if got != want:
            if isinstance(got, str) and got.lstrip().startswith("{"):
                return r.failed("ask_endpoint", "Return the dict itself, not a text made from it: FastAPI turns the dict into JSON.", want, f"a text: {got[:80]}")
            if isinstance(got, str):
                return r.failed("ask_endpoint", "The phone gets only the text of the answer. It needs the sources too: return the whole dict that answer() gives you.", want, repr(got))
            if isinstance(got, dict) and isinstance(got.get("answer"), dict):
                return r.failed("ask_endpoint", "answer() already returns the whole dict, with \"answer\" and \"sources\". Return it as it is, not inside another dict.", want, got)
            return r.failed("ask_endpoint", "Return exactly what answer() gives you.", want, got)
        found[0] = [dict(HITS[1], rerank=fb.MIN_RERANK - 1)]
        fake.reset()
        fake.script = lambda body: "The entry fee is 1,500 rupees."
        got = web.post("/ask", json={"question": "What is the entry fee?"}).json()
        want = {"answer": fb.NOT_FOUND, "sources": []}
        if got != want or fake.chat_requests:
            return r.failed("ask_endpoint", "For a question that the documents do not cover, answer() returns NOT_FOUND without asking the model, and the phone should get exactly that.", want,
                            got if got != want else f"{len(fake.chat_requests)} call to the model")
        r.passed("ask_endpoint", "Fieldbook is a service: a question in, an answer with its sources out, and an honest \"not found\" when the manual is silent.")
    r.task("ask_endpoint", check)
