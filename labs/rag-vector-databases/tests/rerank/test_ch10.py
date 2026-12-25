import r

CHUNKS = [
    {"id": "A", "title": "Bus timetable", "text": "The bus to Pune leaves at 7 in the morning.", "kind": "manual"},
    {"id": "B", "title": "Meeting a tiger", "text": "If you meet a tiger, stand still and do not run. Back away slowly.", "kind": "manual"},
    {"id": "C", "title": "Tiger census", "text": "The tiger census counts pugmarks every four years.", "kind": "report"},
    {"id": "D", "title": "Snakebite", "text": "Keep the person still and carry them to the health centre.", "kind": "manual"},
]
Q = "What should I do if I meet a tiger on the path?"


def wrong_order(ids, scores, top_n):
    """The sentence for a wrong selection or order. scores: the right score of every chunk, by id."""
    order = sorted(scores, key=lambda i: -scores[i])
    if ids == order[::-1][:top_n]:
        return "Those are the worst chunks, worst first: turn the order around, the highest score comes first."
    if ids == order[-top_n:]:
        return "The best chunk is missing: the list was cut while the lowest scores still came first, and turned round afterwards. Turn it round first, then cut."
    if ids == sorted(list(scores)[:top_n], key=lambda i: -scores[i]):
        return f"The model read only the first {top_n} chunks, so {order[2]} never had a chance. Let it read every chunk, sort them all, and cut the list to top_n at the end."
    if ids == list(scores)[:top_n]:
        return ("These are the first chunks in the order in which they came. Sort the chunks by the cross-encoder's scores, highest first, and keep the first top_n. "
                "(If you sorted the scores alone, they no longer belong to the chunks.)")
    return "Sort by the cross-encoder's scores, highest first, and keep the first top_n."


def test_rerank():
    def check():
        import fieldbook as fb

        def read(texts):
            return dict(zip((c["id"] for c in CHUNKS), (float(s) for s in fb.reranker().rerank(Q, texts))))
        right = read([fb.chunk_text(c) for c in CHUNKS])
        original = [dict(c) for c in CHUNKS]
        given = [dict(c) for c in CHUNKS]
        r.trying("with 4 chunks and top_n=3")
        try:
            got = fb.rerank(Q, given, top_n=3)
        except TypeError as e:
            if "generator" in str(e):
                return r.failed("rerank", f"Your function stopped with TypeError: {e}. The reranker hands its scores out one by one. Collect them first, with list(...).")
            if "TextInputSequence" in str(e):
                return r.failed("rerank", "The cross-encoder got something that is not a text. It wants the question first, then a list of texts, one text for each chunk: chunk_text(c) makes it from the chunk.")
            raise
        if not isinstance(got, list):
            return r.failed("rerank", "Return a list of chunks.", "a list", type(got).__name__)
        if len(got) != 3:
            return r.failed("rerank", "With 4 chunks and top_n=3, return 3 chunks.", 3, len(got))
        if not all(isinstance(c, dict) and "id" in c for c in got):
            return r.failed("rerank", "Every result is a chunk (a dict with its id, title and text) with its score added under \"rerank\".", "dicts", type(got[0]).__name__)
        ids = [c["id"] for c in got]
        order = sorted(right, key=lambda i: -right[i])
        if ids != order[:3]:
            return r.failed("rerank", wrong_order(ids, right, 3), order[:3], ids)
        if given != original and [c["id"] for c in given] != [c["id"] for c in original] and all(c in original for c in given):
            return r.failed("rerank", "Your function changed the order of the list it was given: .sort() works on this very list. The index still uses it, so leave it as it is. "
                            "sorted(...) makes a new list.", [c["id"] for c in original], [c["id"] for c in given])
        if given != original:
            return r.failed("rerank", "Your function wrote into the chunks it was given. Return copies: the index keeps its chunks for the next question.",
                            "id, title, text, kind", ", ".join(next(a for a, b in zip(given, original) if a != b)))
        titles, texts = read([c["title"] for c in CHUNKS]), read([c["text"] for c in CHUNKS])
        for c in got:
            i = c["id"]
            if "rerank" not in c:
                return r.failed("rerank", "Add each chunk's score under the key \"rerank\".", round(right[i], 2), "no key \"rerank\"")
            if type(c["rerank"]) is not float:
                return r.failed("rerank", "The score under \"rerank\" must be an ordinary float.", "float", type(c["rerank"]).__name__)
            if abs(c["rerank"] - right[i]) > 1e-3:
                why = (f"Chunk {i} was scored without its title. Give the model chunk_text(c): the title and the text." if abs(c["rerank"] - texts[i]) < 1e-3 else
                       f"Chunk {i} was scored by its title alone. Give the model chunk_text(c): the title and the text." if abs(c["rerank"] - titles[i]) < 1e-3 else
                       f"Chunk {i} carries another chunk's score. The scores come in the order of the texts, so take the chunk and its score from the same position."
                       if any(abs(c["rerank"] - s) < 1e-3 for s in right.values()) else
                       f"The score of chunk {i} is rounded. Leave it as the cross-encoder gives it: whoever prints it can round it." if abs(c["rerank"] - right[i]) <= 0.5 and c["rerank"] in [round(right[i], n) for n in range(3)] else
                       f"The score of chunk {i} is not the cross-encoder's. reranker().rerank(...) reads the question and the chunk together and gives one number for each chunk: that number belongs under \"rerank\".")
                return r.failed("rerank", why, round(right[i], 4), round(c["rerank"], 4))
            lost = [k for k in CHUNKS[0] if k not in c]
            if lost:
                return r.failed("rerank", f"The chunk lost its {' and its '.join(lost)}. Every result is the whole chunk with one key more: the model and the reader still need the rest.",
                                "id, title, text, kind, rerank", ", ".join(c))
        r.trying("with 2 chunks and top_n=5")
        if len(fb.rerank(Q, [dict(c) for c in CHUNKS[:2]], top_n=5)) != 2:
            return r.failed("rerank", "When there are fewer chunks than top_n, return them all.")
        r.passed("rerank", "A cross-encoder reads the question and each chunk together, so it sees what a single vector cannot: which chunk answers.")
    r.task("rerank", check)


def test_two_stage():
    def check():
        import fieldbook as fb

        class Stub:
            def __init__(self):
                self.asked = []

            def hybrid(self, question, k=5):
                self.asked.append(k)
                return [dict(c) for c in CHUNKS][:k]

        fb.rerank("tiger", CHUNKS[:1], top_n=1)   # two_stage uses your rerank
        stub = Stub()
        try:
            got = fb.two_stage(Q, stub, first=3, final=2)
        except AttributeError as e:
            if "Stub" in str(e):
                return r.failed("two_stage", f"Your function uses index.{str(e).split(chr(39))[-2]} for stage 1. Take index.hybrid(question, k=first): it already joins the two searches "
                                "and gives you the candidates.", "index.hybrid(question, k=first)", "index." + str(e).split(chr(39))[-2])
            raise
        if stub.asked == [2]:
            return r.failed("two_stage", "first and final are the wrong way round: with first=3 and final=2, hybrid search must bring 3 candidates, and 2 of them come back.",
                            "hybrid(..., k=3)", "hybrid(..., k=2)")
        if stub.asked == [5]:
            return r.failed("two_stage", "hybrid search was asked for its usual 5 chunks. Tell it how many candidates you want: first, here 3.", "hybrid(..., k=3)", "hybrid(...) without k")
        if not stub.asked:
            return r.failed("two_stage", "The index that your function was given was never asked. Use its hybrid search for stage 1.", "index.hybrid, once", "hybrid was never called")
        if set(stub.asked) != {3}:
            return r.failed("two_stage", "The index's hybrid search has to bring `first` candidates, here 3, and it was asked for " + " and then for ".join(map(str, stub.asked)) + ".", "k = 3", "k = " + ", k = ".join(map(str, stub.asked)))
        if not isinstance(got, list):
            return r.failed("two_stage", "Return the list of chunks that rerank gives you.", "a list", type(got).__name__)
        if any(not isinstance(c, dict) or "id" not in c for c in got):
            return r.failed("two_stage", "Return the chunks themselves, as rerank gives them to you: dicts with id, title, text and the score.", "dicts", type(got[0]).__name__)
        want = [c["id"] for c in fb.rerank(Q, CHUNKS[:3], top_n=2)]
        if [c["id"] for c in got] != want:
            if len(got) != 2:
                return r.failed("two_stage", "With final=2, return the best 2 chunks.", 2, len(got))
            if [c["id"] for c in got] == [c["id"] for c in fb.rerank(Q, CHUNKS[:2], top_n=2)]:
                return r.failed("two_stage", "The candidates were cut to `final` before the cross-encoder read them, so C never had a chance. Let it read all `first` candidates, and cut after that.", want, [c["id"] for c in got])
            return r.failed("two_stage", "Return the best `final` of the candidates by the cross-encoder's score, not in the order of the hybrid search.", want, [c["id"] for c in got])
        if "rerank" not in got[0]:
            return r.failed("two_stage", "Each chunk should still carry its \"rerank\" score: return what rerank gives you.")
        r.passed("two_stage", "Two stages: a fast search casts a wide net, a slow careful model picks from it. Many large search systems work in stages like these."
                 + (f" One thing to save time: the hybrid search ran {len(stub.asked)} times for one question. Keep its answer in a variable, and once is enough." if len(stub.asked) > 1 else ""))
    r.task("two_stage", check)
