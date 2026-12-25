import math

import r

DOCS = [["camera", "trap", "ct-117", "missing"], ["camera", "trap", "batteries", "camera"], ["tiger", "seen"],
        ["the", "camera", "the", "the", "the", "the", "the", "the"], ["gate", "closed", "today"], ["two", "cameras", "and", "their", "traps"]]
UNKNOWN = ["elephant", "boar", "python", "river", "jeep", "radio", "owl", "fence"]
QUERIES = [(["ct-117"], 1.5, 0.75), (["camera"], 1.5, 0.75), (["camera", "batteries", "camera"], 1.5, 0.75), (["elephant"], 1.5, 0.75), (["the", "camera"], 1.5, 0.75),
           (UNKNOWN + ["camera", "trap", "tiger", "gate"], 1.5, 0.75), (["camera", "the"], 1.2, 0.3)]


def right_idf(n, df):
    return math.log((n - df + 0.5) / (df + 0.5) + 1)


def right_gain(idf, tf, k1, b, length, average):
    return idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average))


def bm25(query, docs, k1, b, idf=right_idf, gain=right_gain, terms=set, count=lambda d, t: d.count(t), occurrences=False, average=None):
    """The right scores. The arguments after b rebuild common slips, so that the check can name them."""
    n, average = len(docs), average or sum(len(d) for d in docs) / len(docs)
    out = [0.0] * n
    for term in terms(query):
        df = sum(d.count(term) if occurrences else count(d, term) > 0 for d in docs)
        if df:
            for i, d in enumerate(docs):
                tf = count(d, term)
                if tf:
                    out[i] += gain(idf(n, df), tf, k1, b, len(d), average)
    return out


def safe_log(x, log=math.log):
    return log(x) if x > 0 else 0.0


SLIPS = [({"terms": list}, "A word that stands twice in the question must count once: go through the distinct words, set(query)."),
         ({"idf": lambda n, df: safe_log((n - df + 0.5) / (df + 0.5))}, "The + 1 inside the log is missing: without it, common words get a negative idf."),
         ({"idf": lambda n, df: math.log10((n - df + 0.5) / (df + 0.5) + 1)}, "Use the natural logarithm, math.log, not math.log10."),
         ({"idf": lambda n, df: math.log2((n - df + 0.5) / (df + 0.5) + 1)}, "Use the natural logarithm, math.log, not math.log2."),
         ({"idf": lambda n, df: safe_log(n - df + 0.5 / df + 0.5 + 1)}, "The brackets in the idf are missing: (n - df + 0.5) / (df + 0.5) + 1. Without them, Python divides only 0.5 by df."),
         ({"occurrences": True, "idf": lambda n, df: safe_log((n - df + 0.5) / (df + 0.5) + 1)}, "df is the number of documents that contain the word, not how often it occurs in all of them together."),
         ({"count": lambda d, t: " ".join(d).count(t)}, "\"camera\" is not in the document that says \"cameras\", and \"trap\" is not in the one that says \"traps\". Only whole tokens count: look in the list of tokens, not in a text."),
         ({"count": lambda d, t: int(t in d)}, "tf is how many times the word stands in this document. Yours is 1 as soon as the word is there, and the second document has \"camera\" twice."),
         ({"gain": lambda idf, tf, k1, b, n, avg: idf * tf}, "This is TF-IDF, idf * tf. BM25 multiplies by (k1 + 1) and divides by tf + k1 * (1 - b + b * length / average)."),
         ({"gain": lambda idf, tf, k1, b, n, avg: right_gain(1, tf, k1, b, n, avg)}, "The idf is missing in the gain: a rare word has to count more than a common one."),
         ({"gain": lambda idf, tf, k1, b, n, avg: idf * tf / (tf + k1 * (1 - b + b * n / avg))}, "The top of the fraction is not complete: idf * tf * (k1 + 1)."),
         ({"gain": lambda idf, tf, k1, b, n, avg: right_gain(idf, tf, k1, 0, n, avg)}, "The length of the document is missing in the formula: 1 - b + b * (this document's length) / (average length)."),
         ({"gain": lambda idf, tf, k1, b, n, avg: right_gain(idf, tf, k1, b, len(DOCS), avg)}, "len(docs) is the number of documents. The formula wants the length of this document."),
         ({"gain": lambda idf, tf, k1, b, n, avg: right_gain(idf, tf, k1, b, avg, n)}, "The two lengths are the wrong way round: this document's length, divided by the average length."),
         ({"gain": lambda idf, tf, k1, b, n, avg: idf * tf * (k1 + 1) / (tf + k1 * 1 - b + b * n / avg)}, "k1 multiplies the whole bracket: k1 * (1 - b + b * length / average)."),
         ({"gain": lambda idf, tf, k1, b, n, avg: right_gain(idf, tf, 1.5, 0.75, n, avg)}, "Use the k1 and b that the caller gives, not fixed 1.5 and 0.75. The last call has k1=1.2 and b=0.3."),
         ({"gain": lambda idf, tf, k1, b, n, avg: idf * tf * (k1 + 1) / (tf + b * (1 - k1 + k1 * n / avg))}, "k1 and b stand in each other's places in the bottom of the fraction: tf + k1 * (1 - b + b * length / average)."),
         ({"average": len(DOCS)}, "The average length is all the words of all the documents together, divided by the number of documents. Yours is the number of documents."),
         ({"average": sum(map(len, DOCS))}, "The average length is all the words together, divided by the number of documents. The division is missing.")]


def slip(results):
    """The sentence for the slip that explains every result, or None."""
    import numpy as np

    def near(a, b):
        return np.allclose(a, b, atol=1e-6)
    for options, sentence in SLIPS:
        if all(near(got, bm25(q, DOCS, k1, b, **options)) for (q, k1, b), got in zip(QUERIES, results)):
            return sentence
    parts = [[bm25([t], DOCS, k1, b) for t in set(q)] for q, k1, b in QUERIES]
    if all(all(any(r.close(x, p[i], 1e-6) for p in part) for i, x in enumerate(got)) for got, part in zip(results, parts)):
        return ("Only one word of the question counts in each document. The gains of all its words have to be added up: make the array of zeros once, before the loop over the words, add with +=, and "
                "return after the loop.")
    return None


def test_bm25_scores():
    def check():
        import numpy as np
        import fieldbook as fb
        results = []
        for query, k1, b in QUERIES:
            r.trying(f"with the query {query}{'' if k1 == 1.5 else f', k1={k1}, b={b}'} and six small documents" + (", in which this word does not occur" if query == ["elephant"] else ""))
            got = fb.bm25_scores(query, DOCS) if k1 == 1.5 else fb.bm25_scores(query, DOCS, k1=k1, b=b)
            if not isinstance(got, np.ndarray):
                return r.failed("bm25_scores", "Return a NumPy array with one score per document.", "a NumPy array", type(got).__name__)
            if got.shape != (len(DOCS),):
                return r.failed("bm25_scores", "Return one score per document.", (len(DOCS),), got.shape)
            results.append(got)
        for (query, k1, b), got in zip(QUERIES, results):
            want = bm25(query, DOCS, k1, b)
            if not np.allclose(got, want, rtol=0, atol=6e-4):          # three decimals, as the lesson's table has them, are right, too
                known = [t for t in query if t not in UNKNOWN]
                tip = slip(results) or ("They are rounded. Give them back as they are: whoever prints them can round them." if np.allclose(got, want, rtol=0, atol=0.051) else None)
                if not tip and known and len(known) < len(query) and np.allclose(results[1], bm25(["camera"], DOCS, 1.5, 0.75), atol=1e-6):
                    tip = "Some of these words are in no document. Such a word changes nothing: skip it and go on with the next one."
                tip = tip or ("Check both formulas: idf = log((n - df + 0.5) / (df + 0.5) + 1), and each document that has the word gains "
                              "idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average)).")
                return r.failed("bm25_scores", f"The scores for the query {query}{'' if k1 == 1.5 else f' with k1={k1} and b={b}'} are not right. {tip}", [round(x, 3) for x in want], [round(float(x), 3) for x in got])
        r.trying("with the question CT-112 and the real chunks")
        corpus = fb.load_corpus()
        toks = [fb.tokens(fb.chunk_text(c)) for c in corpus]
        best = corpus[int(np.argmax(fb.bm25_scores(fb.tokens("CT-112"), toks)))]["id"]
        if best != "R-0301":
            return r.failed("bm25_scores", "On the real chunks, CT-112 should find report R-0301 first.", "R-0301", best)
        r.passed("bm25_scores", "BM25, the default ranking formula of Lucene and Elasticsearch: exact words, rare ones counted most.")
    r.task("bm25_scores", check)


CASES = [(([["a", "b"], ["b", "c"]], 60), ["b", "a", "c"]), (([["x", "y", "z"]], 60), ["x", "y", "z"]),
         (([["a", "b", "c"], ["c", "b", "a"], ["c"]], 60), ["c", "a", "b"]), (([["a", "b"], ["b", "a"], ["a"]], 1), ["a", "b"]),
         (([["a", "b", "c"], ["c", "d", "b"]], 1), ["c", "b", "a", "d"]), (([["d", "b"], []], 60), ["d", "b"]), (([["a", "b", "c"], ["c", "d", "b"]], 0), ["c", "a", "b", "d"])]


def merged(rankings, k, share=lambda k, rank: 1 / (k + rank), add=lambda old, new: old + new, lowest=False):
    """The right order. The last three arguments rebuild common slips."""
    points = {}
    for ranking in rankings:
        for rank, x in enumerate(ranking, start=1):
            points[x] = add(points[x], share(k, rank)) if x in points else share(k, rank)
    return sorted(points, key=lambda x: points[x] if lowest else -points[x])


def first_seen(rankings):
    return list(dict.fromkeys(x for ranking in rankings for x in ranking))


RRF_SLIPS = [
    (lambda rs, k: merged(rs, k, lowest=True), "The highest total must come first, and you returned the lowest first."),
    (lambda rs, k: merged(rs, k, share=lambda k, rank: 1 / (k + rank - 1)) if k else None, "The first place has rank 1, not 0 (enumerate starts at 0 unless you say start=1). In the call with k=1, b gets 1/3 + 1/4, more than a's 1/2."),
    (lambda rs, k: merged(rs, 60), "Use the k that the caller gives, not a fixed 60."),
    (lambda rs, k: merged(rs, k, add=max), "Only the best place of each id counts in your totals. An id gets a share from every ranking it appears in: add them up."),
    (lambda rs, k: merged(rs, k, add=lambda old, new: new), "Each ranking writes over what an id got from the one before. Add the new share to the old total."),
    (lambda rs, k: merged(rs, k)[:k] if k else [], "k is the number in 1 / (k + rank), not how many ids to return. Return every id, once."),
    (lambda rs, k: [x for x in merged(rs, k) if all(x in ranking for ranking in rs)], "Your result has only the ids that are in every ranking. An id that is in one of them belongs in it, too."),
    (lambda rs, k: merged(rs, k, share=lambda k, rank: rank, lowest=True), "You added up the ranks themselves, so an id that is missing from a ranking looks good. Every ranking gives 1 / (k + rank), and the highest total wins."),
    (lambda rs, k: merged(rs, k, share=lambda k, rank: 1 / k + rank) if k else None, "The brackets are missing: 1 / (k + rank). Without them, Python divides 1 by k and then adds the rank."),
    (lambda rs, k: first_seen(rs), "The ids stand in the order in which you met them. Sort them by their totals, the highest first."),
    (lambda rs, k: sorted(first_seen(rs)), "The ids are sorted by their names. Sort them by their totals, the highest first: sorted takes a key."),
    (lambda rs, k: merged(rs[:1], k), "Only the first ranking counts. Is the return inside the loop? It has to stand after it."),
    (lambda rs, k: merged([ranking[:min(map(len, rs))] for ranking in rs], k), "The longer rankings were cut to the length of the shortest one (zip does that). Every ranking counts to its end, and one of them can be empty."),
]


def test_rrf_fuse():
    def check():
        import fieldbook as fb
        done, stopped = [], None
        for (rankings, k), want in CASES:
            call = f"rrf({rankings}, k={k})"
            r.trying(f"in the call {call}")
            try:
                got = fb.rrf([list(ranking) for ranking in rankings], k=k)
            except ZeroDivisionError:
                stopped = f"{call} divided by zero: the first place has rank 1, not 0 (enumerate(..., start=1))."
                break
            except (IndexError, ValueError) as e:
                if len(rankings) == 2 and rankings[1]:
                    raise
                many = f"{len(rankings)} ranking" + ("" if len(rankings) == 1 else "s")
                stopped = (f"{call} stopped with {type(e).__name__}: {e}. " + ("BM25 finds nothing for some questions, so a ranking can be empty." if not rankings[-1] else
                           f"rankings can hold any number of rankings, and here it holds {many}. Go through all there are."))
                break
            if not isinstance(got, (list, tuple)):
                return r.failed("rrf_fuse", "Return a list of ids, best first.", "a list", type(got).__name__)
            if got and all(isinstance(x, (tuple, list)) for x in got):
                return r.failed("rrf_fuse", "Return the ids alone, without their scores.", want, got)
            done.append(list(got))
        n = next((n for n, got in enumerate(done) if got != CASES[n][1]), None)
        if n is not None:
            (rankings, k), want = CASES[n]
            sentence = next((text for give, text in RRF_SLIPS if all(give(*case) == got for (case, _), got in zip(CASES, done))), None)
            if not sentence and len(set(done[n])) < len(done[n]):
                sentence = "Every id appears once in the result, also when several rankings have it."
            return r.failed("rrf_fuse", f"rrf({rankings}, k={k}): " + (sentence or "every ranking an id appears in gives it 1 / (k + rank), and the first place has rank 1. Add them up for each id."), want, done[n])
        if stopped:
            return r.failed("rrf_fuse", stopped)
        r.passed("rrf_fuse", "Reciprocal rank fusion: rankings merged by position alone, so scores on different scales never need to be compared.")
    r.task("rrf_fuse", check)
