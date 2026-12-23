"""Fieldbook, the rangers' assistant of the Vanrai Hills Wildlife Sanctuary: everything built up to chapter 4.
Each chapter adds its part at the bottom; the parts above it are finished."""
from functools import lru_cache
from pathlib import Path
import json
import re

import numpy as np

# ---------------------------------------------------------------- chapter 1: words and prompts

STOPWORDS = set("""a an and are as at be by can do does for from has have how i if in is it its me my of on or our
should so that the their them then there they this to was we what when where which who why will with you your""".split())


def load_sections(path="data/manual.md"):
    """The manual's sections: [{"id": "FM-4.2", "title": "Meeting a tiger", "text": "..."}, ...].
    The cutting itself is the work of section_chunks, further down in this file."""
    # Until chapter 3 this function cut the manual by itself. From chapter 4 on it uses your own
    # section_chunks. Now only one place in the program knows where a section starts and ends,
    # and when the layout of the manual changes, only that place has to change.
    text = Path(path).read_text()
    sections = section_chunks(text)
    return sections


def words(text):
    """The words of a text that carry meaning, in lower case: "Meeting a tiger!" gives {"meeting", "tiger"}."""
    return {w for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower()) if len(w) > 2 and w not in STOPWORDS}


def keyword_search(question, sections, k=3):
    """The k sections that share the most words with the question, best first. Sections with no shared word are
    left out; equal scores keep the manual's order."""
    asked = words(question)
    scored = []
    for position, section in enumerate(sections):
        shared = len(asked & words(section["title"] + " " + section["text"]))
        if shared > 0:
            scored.append((shared, position, section))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [section for _, _, section in scored[:k]]


SYSTEM = ("You are Fieldbook, the assistant for rangers of the Vanrai Hills Wildlife Sanctuary. Answer only from the "
          "manual sections you are given, in at most three sentences, and name the section you used, like [FM-4.2]. "
          "If the sections do not answer the question, say that the manual does not cover it.")


def build_prompt(question, sections):
    """The messages for the model: SYSTEM, then one user message with the sections and the question."""
    context = "\n\n".join(f"[{s['id']}] {s['title']}\n{s['text']}" for s in sections)
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Manual sections:\n\n{context}\n\nQuestion: {question}"},
    ]

# ---------------------------------------------------------------- chapter 2: embeddings


@lru_cache(maxsize=1)
def model():
    """The embedding model, BAAI/bge-small-en-v1.5: 33 million weights, on your own CPU. Loaded once."""
    from fastembed import TextEmbedding
    return TextEmbedding("BAAI/bge-small-en-v1.5")


def embed(texts):
    """One row of 384 numbers for each text, as a float32 matrix (len(texts) rows, 384 columns)."""
    return np.array(list(model().embed(list(texts))), dtype=np.float32)


def cosine(a, b):
    """How alike two vectors point: 1.0 the same direction, 0.0 unrelated, -1.0 opposite."""
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

# ---------------------------------------------------------------- chapter 3: nearest neighbours


def normalize(m):
    """Every row (or a single vector) scaled to length 1, so that a dot product is the cosine."""
    m = np.asarray(m, dtype=np.float32)
    return m / np.linalg.norm(m, axis=-1, keepdims=True)


def top_k(query, matrix, k=3):
    """The k rows of a normalized matrix closest to a normalized query, as [(row, score), ...], best first."""
    scores = matrix @ query
    k = min(k, len(scores))
    best = np.argpartition(-scores, k - 1)[:k]
    best = best[np.argsort(-scores[best])]
    return [(int(i), float(scores[i])) for i in best]


def fake_embeddings(n, dim=384, seed=0):
    """n random vectors shaped like real embeddings, for measuring speed at sizes the sanctuary's own documents
    will never reach. Real embeddings use only a few directions of their 384 (texts about similar things sit close
    together), so these are made in 24 dimensions, grouped around 500 topics, then spread into 384 and given length 1."""
    rng = np.random.default_rng(seed)
    basis = np.random.default_rng(42).standard_normal((24, dim), dtype=np.float32)   # the same for every call
    topics = np.random.default_rng(43).standard_normal((500, 24), dtype=np.float32)
    out = np.empty((n, dim), dtype=np.float32)
    for start in range(0, n, 50_000):
        stop = min(n, start + 50_000)
        latent = topics[rng.integers(0, 500, stop - start)] + rng.standard_normal((stop - start, 24), dtype=np.float32)
        out[start:stop] = latent @ basis + 0.5 * rng.standard_normal((stop - start, dim), dtype=np.float32)
    return normalize(out)

# ---------------------------------------------------------------- chapter 4: chunks


def word_chunks(text, size=120, overlap=20):
    """The text cut into pieces of `size` words; each piece repeats the last `overlap` words of the one before."""
    # TODO (task word_chunks): return the windows as a list of texts. A new window starts size - overlap words
    #   after the last one, and the window that reaches the last word of the text is the last window.
    raise NotImplementedError("task word_chunks")


def section_chunks(markdown):
    """One chunk per "## " section of a Markdown text: {"id": "FM-4.2", "title": "Meeting a tiger", "text": "..."}."""
    # TODO (task section_chunks): return one dict per section, in the order of the document. A section starts at a
    #   line like "## FM-4.2 Meeting a tiger": the first word is its id, the rest its title. The lines below, up
    #   to the next section, are its text, on one line with single spaces. What stands before the first section
    #   (the document's title and introduction) is not a section.
    raise NotImplementedError("task section_chunks")


def load_corpus(manual="data/manual.md", reports="data/reports.jsonl"):
    """Every chunk Fieldbook searches: the manual's sections and the patrol reports, each with its metadata."""
    chunks = [dict(c, kind="manual", zone="all") for c in section_chunks(Path(manual).read_text())]
    for line in Path(reports).read_text().splitlines():
        r = json.loads(line)
        chunks.append({"id": r["id"], "title": f"Patrol report {r['id']}, {r['date']}, beat {r['beat']}",
                       "text": r["text"], "kind": "report", "zone": r["zone"], "beat": r["beat"], "date": r["date"]})
    return chunks


def chunk_text(chunk):
    """What gets embedded and searched: the title, then the text."""
    return chunk["title"] + ". " + chunk["text"]


def load_questions(path="data/questions.json"):
    """The test questions, each with the ids of the chunks that answer it."""
    return json.loads(Path(path).read_text())
