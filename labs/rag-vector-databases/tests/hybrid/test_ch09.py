import math

import r


def reference(query, docs, k1=1.5, b=0.75, repeat=False, plus=1.0, log=math.log, occurrences=False, whole=False):
    """The right scores. The last five arguments rebuild common slips, so that the check can name them."""
    n = len(docs)
    avg = sum(len(d) for d in docs) / n
    out = [0.0] * n
    for term in (query if repeat else set(query)):
        df = sum(d.count(term) if occurrences else term in d for d in docs)
        inside = (n - df + 0.5) / (df + 0.5) + plus if df else 0
        if not df or inside <= 0:
            continue
        for i, d in enumerate(docs):
            tf = d.count(term)
            if tf:
                out[i] += log(inside) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * (n if whole else len(d)) / avg))
    return out


SLIPS = [({"repeat": True}, "A word that stands twice in the question must count once: go through the distinct words, set(query)."),
         ({"plus": 0.0}, "The + 1 inside the log is missing: without it, common words get a negative idf."),
         ({"log": math.log10}, "Use the natural logarithm, math.log, not math.log10."),
         ({"log": math.log2}, "Use the natural logarithm, math.log, not math.log2."),
         ({"occurrences": True}, "df is the number of documents that contain the word, not how often it occurs in all of them together."),
         ({"b": 0.0}, "The length of the document is missing in the formula: 1 - b + b * (this document's length) / (average length)."),
         ({"whole": True}, "len(docs) is the number of documents. The formula wants the length of this document.")]


def test_bm25_scores():
    def check():
        import numpy as np
        import fieldbook as fb
        docs = [["camera", "trap", "ct-117", "missing"], ["camera", "trap", "batteries", "camera"], ["tiger", "seen"],
                ["the", "camera", "the", "the", "the", "the", "the", "the"], ["gate", "closed", "today"]]
        for query in (["ct-117"], ["camera"], ["camera", "batteries", "camera"], ["elephant"], ["the", "camera"]):
            r.trying(f"with the query {query} and five small documents" + (", in which this word does not occur" if query == ["elephant"] else ""))
            got = fb.bm25_scores(query, docs)
            want = reference(query, docs)
            if not isinstance(got, np.ndarray):
                return r.failed("bm25_scores", "Return a NumPy array with one score per document.", "a NumPy array", type(got).__name__)
            if got.shape != (len(docs),):
                return r.failed("bm25_scores", "Return one score per document.", (len(docs),), got.shape)
            if not np.allclose(got, want, atol=1e-6):
                tip = next((text for options, text in SLIPS if np.allclose(got, reference(query, docs, **options), atol=1e-6)),
                           "Check both formulas: idf = log((n - df + 0.5) / (df + 0.5) + 1), and each document that has the word gains "
                           "idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average)).")
                return r.failed("bm25_scores", f"The scores for the query {query} are not right. {tip}", [round(x, 3) for x in want], [round(float(x), 3) for x in got])
        r.trying("with the question CT-112 and the real chunks")
        corpus = fb.load_corpus()
        toks = [fb.tokens(fb.chunk_text(c)) for c in corpus]
        best = corpus[int(np.argmax(fb.bm25_scores(fb.tokens("CT-112"), toks)))]["id"]
        if best != "R-0301":
            return r.failed("bm25_scores", "On the real chunks, CT-112 should find report R-0301 first.", "R-0301", best)
        r.passed("bm25_scores", "BM25, the default ranking formula of Lucene and Elasticsearch: exact words, rare ones counted most.")
    r.task("bm25_scores", check)


def test_rrf_fuse():
    def check():
        import fieldbook as fb
        cases = [(([["a", "b"], ["b", "c"]], 60), ["b", "a", "c"]), (([["x", "y", "z"]], 60), ["x", "y", "z"]),
                 (([["a", "b", "c"], ["c", "b", "a"], ["c"]], 60), ["c", "a", "b"]), (([["a", "b"], ["b", "a"], ["a"]], 1), ["a", "b"]),
                 (([["a", "b", "c"], ["c", "d", "b"]], 1), ["c", "b", "a", "d"]), (([["a", "b", "c"], ["c", "d", "b"]], 0), ["c", "a", "b", "d"])]
        for (rankings, k), want in cases:
            call = f"rrf({rankings}, k={k})"
            r.trying(f"in the call {call}")
            try:
                got = fb.rrf(rankings, k=k)
            except ZeroDivisionError:
                return r.failed("rrf_fuse", f"{call} divided by zero: the first place has rank 1, not 0 (enumerate(..., start=1)).")
            if not isinstance(got, (list, tuple)):
                return r.failed("rrf_fuse", "Return a list of ids, best first.", "a list", type(got).__name__)
            got = list(got)
            if got != want:
                if got and all(isinstance(x, (tuple, list)) for x in got):
                    return r.failed("rrf_fuse", "Return the ids alone, without their scores.", want, got)
                if len(got) > 1 and got == want[::-1]:
                    return r.failed("rrf_fuse", f"{call}: the highest total must come first, and you returned the lowest first.", want, got)
                if k == 1 and got == ["c", "a", "b", "d"]:
                    return r.failed("rrf_fuse", f"{call}: the first place has rank 1, not 0. b gets 1/3 + 1/4 here, more than a's 1/2 (enumerate starts at 0 unless you say start=1).", want, got)
                if k == 0 and got == ["c", "b", "a", "d"]:
                    return r.failed("rrf_fuse", f"{call}: use the k that the caller gives, not a fixed 60.", want, got)
                return r.failed("rrf_fuse", f"{call}: every ranking an id appears in gives it 1 / (k + rank), and the first place has rank 1. Add them up for each id.", want, got)
        r.passed("rrf_fuse", "Reciprocal rank fusion: rankings merged by position alone, so scores on different scales never need to be compared.")
    r.task("rrf_fuse", check)
