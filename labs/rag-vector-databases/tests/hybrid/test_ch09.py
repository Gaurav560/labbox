import importlib
import math
import os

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


# best_of_both is judged by what it finds: on the 26 questions that the learner has, and on these, which the lesson does not show. The first eight
# have a code in them. (286 designs were tried when the task was written: 42 reached the numbers on the 26, and all of these passed here, too.)
NEW = [("What did the patrol of B-04 find?", ["R-0401"]), ("Where is CT-160?", ["FM-3.1"]), ("R-0409", ["R-0409"]), ("report r-0306", ["R-0306"]), ("What is in R-0410?", ["R-0410"]),
       ("pl-1", ["FM-2.3"]), ("What is Form HW-3 for?", ["FM-8.2", "R-0302"]), ("What did tower T3 see?", ["R-0306"]),
       ("How many cameras hang in the forest?", ["FM-3.1"]), ("Which plasters and pills do we carry?", ["FM-9.1"]), ("Which hours are the lookouts on duty in the dry months?", ["FM-5.2"]),
       ("Venomous reptiles?", ["FM-4.6", "R-0309"]), ("We found a dead tiger. What now?", ["FM-7.3"]), ("May I erase blurry pictures from the card?", ["FM-3.2"]),
       ("Where can guests buy a ticket for the jeep tour?", ["FM-1.2", "FM-6.1"]), ("Can a scientist go into the closed part of the forest?", ["FM-6.4", "FM-1.1"])]
AT_LEAST_FIRST = 20


class SecondModel(Exception):
    """The learner's search loaded a cross-encoder."""


def coded(question):
    return any(sign.isdigit() for sign in question)


def wrong_form(got, question, k, known):
    """What is wrong with the list itself: (message, expected, actual), or None."""
    if not isinstance(got, (list, tuple)):
        return "Return a list of ids, best first.", "a list", type(got).__name__
    if any(isinstance(x, dict) for x in got):
        return "Return the ids of the chunks and not the whole chunks. (index.hybrid gives chunks, index.dense and index.keyword give ids.)", "['FM-4.2', ...]", f"[{{'id': '{got[0].get('id')}', ...}}, ...]" if isinstance(got[0], dict) else str(got)[:80]
    if any(isinstance(x, (tuple, list)) for x in got):
        return "Return the ids alone, without their scores.", "['FM-4.2', ...]", str(list(got)[:2])
    strange = [x for x in got if x not in known]
    if strange:
        rows = " These are places in the list of chunks: index.chunks[place][\"id\"] is the id." if any(not isinstance(x, str) for x in strange) else ""
        return f"No chunk has the id {strange[0]!r}.{rows}", "ids such as FM-4.2 and R-0301", str(list(got)[:5])
    twice = next((x for x in got if list(got).count(x) > 1), None)
    if twice:
        return f"The id {twice} is in your list more than once. The dashboard would show the same chunk twice.", "every id once", ", ".join(got)
    if len(got) != k:
        why = "Word search finds only chunks that share a word with the question, so it can bring fewer than k, or none. Fill the list up." if len(got) < k else "k says how many ids the caller wants."
        return f"With k={k}, {len(got)} id{' comes' if len(got) == 1 else 's come'} back. {why}", f"{k} id" + ("" if k == 1 else "s"), ", ".join(got) or "an empty list"
    return None


def test_best_of_both(monkeypatch):
    name = "best_of_both"

    def check():
        if not os.path.exists("best_of_both.py"):
            return r.failed(name, "The file best_of_both.py is not in the folder 09-hybrid.")
        if r.unreadable("best_of_both"):
            return r.failed(name, r.unreadable("best_of_both"))
        search = getattr(importlib.import_module("best_of_both"), "best_of_both", None)
        if not callable(search):
            return r.failed(name, "best_of_both.py has no function best_of_both any more. Was it renamed? Check looks for it under this name.")
        import fieldbook as fb
        from fastembed.rerank import cross_encoder

        def second_model(*args, **kwargs):
            raise SecondModel
        monkeypatch.setattr(cross_encoder.TextCrossEncoder, "__init__", second_model)
        index = fb.Index(fb.load_corpus())
        known = {c["id"] for c in index.chunks}

        def ask(question, k=5):
            r.trying(f'with the question "{question}"' + ("" if k == 5 else f" and k={k}"))
            got = search(question, index) if k == 5 else search(question, index, k=k)
            return got, wrong_form(got, question, k, known)

        def found(questions):
            """[(question, right ids, what came back), ...], or the first wrong form."""
            rows = []
            for question, right in questions:
                got, wrong = ask(question)
                if wrong:
                    return None, (f'The question "{question}": {wrong[0]}', *wrong[1:])
                rows.append((question, right, list(got)))
            return rows, None

        try:
            rows, wrong = found([(q["question"], q["answers"]) for q in fb.load_questions()])
            if wrong:
                return r.failed(name, *wrong)
            lost = [row for row in rows if not set(row[2]) & set(row[1])]
            first = [row for row in rows if row[2][0] in row[1]]
            same = next((sentence for one, sentence in (
                (index.dense, "This is dense search alone. To an embedding, one code looks like another, and word search can tell them apart."),
                (index.keyword, "This is word search alone. It knows only the words of the documents, and people use their own."),
                (lambda q, k: [c["id"] for c in index.hybrid(q, k)], "This is hybrid search as it was. RRF gives both searches the same say in every question, whether word search knows something or not."))
                if all(one(q, 5) == got for q, _, got in rows)), "") if lost or len(first) < AT_LEAST_FIRST else ""
            if lost:
                why = same or ("That is worse than either of the two searches alone. Do the best ids stand at the front? Sorting puts the smallest number first." if len(lost) > len(rows) / 2 else
                               "All of them have a code in them. Word search finds codes, so let it have more to say there." if all(coded(q) for q, _, _ in lost) else
                               "None of them has a code in it. In everyday questions word search mostly brings noise, so let it have less to say there." if not any(coded(q) for q, _, _ in lost) else
                               "There are questions with a code among them, and questions in everyday words. The two kinds need a different mix.")
                q, right, got = lost[0]
                return r.failed(name, f"Of the {len(rows)} test questions, {len(rows) - len(lost)} have a right chunk in your top 5, and it should be all of them. Lost: " + "; ".join(f'"{x[0]}"' for x in lost[:3])
                                + (f" and {len(lost) - 3} more" if len(lost) > 3 else "") + f". {why}", f"{' or '.join(right)} for \"{q}\"", ", ".join(got))
            if len(first) < AT_LEAST_FIRST:
                worse = [q for q, right, got in rows if index.dense(q, 1)[0] in right and got[0] not in right]
                return r.failed(name, f"All {len(rows)} test questions have a right chunk in your top 5. But it comes first for only {len(first)} of them, and dense search alone has it first for {AT_LEAST_FIRST}. "
                                "Dense search has these first, and you do not: " + "; ".join(f'"{q}"' for q in worse[:3]) + ". In such questions word search should not be able to push its own chunks in front.",
                                f"first for {AT_LEAST_FIRST} or more", f"first for {len(first)}")

            rows, wrong = found(NEW)
            if wrong:
                return r.failed(name, *wrong)
            lost = [row for row in rows if not set(row[2]) & set(row[1])]
            if lost:
                q, right, got = lost[0]
                if len(first) == 26:
                    why = "On the known ones it was right every single time. If your code holds the answers to these questions, it has learned nothing for the next one."
                elif q != q.upper() and coded(q) and set(ask(q.upper())[0]) & set(right):
                    why = "In capital letters the same question finds it. People type codes in small letters, too."
                elif coded(q):
                    why = "The question has a code in it. Not only camera traps have codes: forms, beats, towers and reports have them, too."
                elif not index.keyword(q):
                    why = "No chunk has a single word of this question, so word search finds nothing, and all its scores are 0. Do you divide by the best of them? What is left then is dense search."
                else:
                    why = "It is asked in everyday words, and dense search has the answer in its first place. Word search should not be able to push it out."
                return r.failed(name, f'Your search does well on the 26 questions that you know. Of {len(rows)} new ones it loses {len(lost)}. One of them: "{q}". {why}',
                                f"{' or '.join(right)} in the top 5", ", ".join(got))
            for question, k in (("What did CT-112 record?", 1), ("Can tourists get out of the jeep to take photos?", 3), ("CT-199", 10), ("Venomous reptiles?", 10)):
                got, wrong = ask(question, k)
                if wrong:
                    return r.failed(name, f'The question "{question}": {wrong[0]}', *wrong[1:])
        except r.StillRunning as e:
            here = [f for f in r.own_lines(e) if f.filename.endswith("best_of_both.py")]
            if not here:
                raise
            return r.failed(name, f"Your search did not come back {r.WHEN}: {e}. It was at line {here[-1].lineno} of best_of_both.py: {here[-1].line[:120]}   Is there a loop that waits for more ids than there are? "
                            "Word search finds only chunks that share a word with the question.")
        except SecondModel:
            return r.failed(name, "Your search loads a second model that reads the chunks. The next chapter does that, and it takes about half a second for each question. Here the answer has to be there while somebody is still typing: "
                            "use only what index has.")
        r.passed(name, f"The right chunk is first for {len(first)} of the 26 test questions and in the top 5 for all of them, and for 16 new questions, too. Dense search alone has 20 and 24, hybrid search 15 and 24.")
    r.task(name, check)
