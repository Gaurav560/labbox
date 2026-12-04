"""The handbook as chunks with embedding vectors, and a search over them by cosine similarity."""
import json
import math
import os
from pathlib import Path

DATA = Path(__file__).parent / "data"
INDEX = Path(os.environ.get("LEDGERLINE_INDEX", "/opt/ledgerline/index"))  # the vectors live in the image, not in each folder
EMBED_MODEL = "lab-embed"


def sections() -> list[dict]:
    """One chunk per handbook section: {"id": "06-rates-garments", "title": ..., "text": ...}."""
    out = []
    for path in sorted((DATA / "handbook").glob("*.md")):
        title, _, body = path.read_text().partition("\n\n")
        out.append({"id": path.stem, "title": title.lstrip("# ").strip(), "text": body.strip()})
    return out


def load_index(name: str = "handbook_index.json") -> list[dict]:
    """Chunks with their text-embedding-3-small vectors, computed once when the handbook was written."""
    return json.loads((INDEX / name).read_text())


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def search(client, query: str, k: int = 3, index: list[dict] | None = None) -> list[dict]:
    """The k chunks closest to the query: [{"id", "title", "text", "score"}], best first."""
    index = index if index is not None else load_index()
    vector = client.embeddings.create(model=EMBED_MODEL, input=query).data[0].embedding
    scored = [{**{k2: c[k2] for k2 in ("id", "title", "text")}, "score": round(cosine(vector, c["vector"]), 4)} for c in index]
    return sorted(scored, key=lambda c: -c["score"])[:k]
