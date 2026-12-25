"""Chapter 13: Fieldbook as a web service. Run with  uvicorn app:app --host 0.0.0.0 --port 8000  and,
in a second terminal,  curl "localhost:8000/search?q=leopard+in+a+village&kind=report"   or   curl -X POST localhost:8000/ask -d ..."""
from functools import lru_cache

from fastapi import FastAPI
from openai import OpenAI
from pydantic import BaseModel

from fieldbook import Index, answer, load_corpus, rerank, rrf

app = FastAPI(title="Fieldbook")


@lru_cache(maxsize=1)
def index():
    """Built once, on the first request: every chunk embedded and tokenized (one or two seconds)."""
    return Index(load_corpus())


@lru_cache(maxsize=1)
def client():
    return OpenAI()


def find(q, kind=None, zone=None, k=5):
    """Two-stage search among the chunks that match the filters. Both rankings are filtered first and cut to 20
    afterwards: the other way round, chunks that nobody asked for push out the ones that match."""
    full = index()
    matching = {c["id"]: c for c in full.chunks if kind in (None, c["kind"]) and zone in (None, c["zone"])}
    everything = len(full.chunks)
    by_meaning = [i for i in full.dense(q, k=everything) if i in matching][:20]
    by_words = [i for i in full.keyword(q, k=everything) if i in matching][:20]
    candidates = [matching[i] for i in rrf([by_meaning, by_words])[:20]]
    return rerank(q, candidates, top_n=k) if candidates else []


class Question(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/search")
def search(q: str, kind: str | None = None, zone: str | None = None, k: int = 5):
    # TODO (task search_endpoint): answer with a dict that holds the question under "query" and, under "results",
    #   one small dict for every chunk that find() returns: its "id", its "title" and its "score". The score is the
    #   chunk's "rerank" value, rounded to 2 places. All four parameters matter to find().
    raise NotImplementedError("task search_endpoint")


@app.post("/ask")
def ask(body: Question):
    # TODO (task ask_endpoint): answer the question that a phone has sent, from the five best chunks for it, or say that
    #   the documents are silent. The lesson's table has both cases, and every part you need is already in this file.
    raise NotImplementedError("task ask_endpoint")
