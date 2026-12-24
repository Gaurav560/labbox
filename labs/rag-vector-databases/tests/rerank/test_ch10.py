import r

CHUNKS = [
    {"id": "A", "title": "Bus timetable", "text": "The bus to Pune leaves at 7 in the morning."},
    {"id": "B", "title": "Meeting a tiger", "text": "If you meet a tiger, stand still and do not run. Back away slowly."},
    {"id": "C", "title": "Tiger census", "text": "The tiger census counts pugmarks every four years."},
    {"id": "D", "title": "Snakebite", "text": "Keep the person still and carry them to the health centre."},
]


def test_rerank():
    def check():
        import numpy as np
        import fieldbook as fb
        q = "What should I do if I meet a tiger on the path?"
        scores = list(fb.reranker().rerank(q, [fb.chunk_text(c) for c in CHUNKS]))
        order = [CHUNKS[i]["id"] for i in np.argsort(scores)[::-1]]
        original = [dict(c) for c in CHUNKS]
        given = [dict(c) for c in CHUNKS]
        r.trying("with 4 chunks and top_n=3")
        try:
            got = fb.rerank(q, given, top_n=3)
        except TypeError as e:
            if "generator" in str(e):
                return r.failed("rerank", f"Your function stopped with TypeError: {e}. The reranker hands its scores out one by one. Collect them first, with list(...).")
            raise
        if not isinstance(got, list):
            return r.failed("rerank", "Return a list of chunks.", "a list", type(got).__name__)
        if len(got) != 3:
            return r.failed("rerank", "With 4 chunks and top_n=3, return 3 chunks.", 3, len(got))
        if not all(isinstance(c, dict) and "id" in c for c in got):
            return r.failed("rerank", "Every result is a chunk (a dict with its id, title and text) with its score added under \"rerank\".", "dicts", type(got[0]).__name__)
        ids = [c["id"] for c in got]
        if ids != order[:3]:
            if ids == order[::-1][:3]:
                return r.failed("rerank", "Those are the worst chunks, worst first: turn the order around, the highest score comes first.", order[:3], ids)
            return r.failed("rerank", "Sort by the cross-encoder's scores, highest first, and keep the first top_n.", order[:3], ids)
        if given != original and [c["id"] for c in given] != [c["id"] for c in original] and all(c in original for c in given):
            return r.failed("rerank", "Your function changed the order of the list it was given: .sort() works on this very list. The index still uses it, so leave it as it is. "
                            "sorted(...) makes a new list.", [c["id"] for c in original], [c["id"] for c in given])
        if given != original:
            return r.failed("rerank", "Your function wrote into the chunks it was given. Return copies: the index keeps its chunks for the next question.",
                            "id, title, text", ", ".join(next(a for a, b in zip(given, original) if a != b)))
        only_text = dict(zip((c["id"] for c in CHUNKS), fb.reranker().rerank(q, [c["text"] for c in CHUNKS])))
        right = dict(zip((c["id"] for c in CHUNKS), scores))
        for c in got:
            if "rerank" not in c:
                return r.failed("rerank", "Add each chunk's score under the key \"rerank\".", round(float(right[c["id"]]), 2), "no key \"rerank\"")
            if not isinstance(c["rerank"], float):
                return r.failed("rerank", "The score under \"rerank\" must be an ordinary float.", "float", type(c["rerank"]).__name__)
            if abs(c["rerank"] - right[c["id"]]) > 1e-3:
                if abs(c["rerank"] - only_text[c["id"]]) < 1e-3:
                    return r.failed("rerank", f"Chunk {c['id']} was scored without its title. Give the model chunk_text(c): the title and the text.", round(float(right[c["id"]]), 2), round(c["rerank"], 2))
                return r.failed("rerank", f"Chunk {c['id']} carries another chunk's score. The scores come in the order of the texts, so take the chunk and its score from the same position.",
                                round(float(right[c["id"]]), 2), round(c["rerank"], 2))
        r.trying("with 2 chunks and top_n=5")
        if len(fb.rerank(q, [dict(c) for c in CHUNKS[:2]], top_n=5)) != 2:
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
        q = "What should I do if I meet a tiger on the path?"
        try:
            got = fb.two_stage(q, stub, first=3, final=2)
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
        if stub.asked != [3]:
            return r.failed("two_stage", "Ask the index's hybrid search once, for `first` candidates.", "k = 3, once", f"k = {stub.asked}" if stub.asked else "hybrid was never called")
        if not isinstance(got, list):
            return r.failed("two_stage", "Return the list of chunks that rerank gives you.", "a list", type(got).__name__)
        want = [c["id"] for c in fb.rerank(q, CHUNKS[:3], top_n=2)]
        if [c["id"] for c in got] != want:
            if len(got) != 2:
                return r.failed("two_stage", "With final=2, return the best 2 chunks.", 2, len(got))
            return r.failed("two_stage", "Return the best `final` of the candidates by the cross-encoder's score, not in the order of the hybrid search.", want, [c["id"] for c in got])
        if "rerank" not in got[0]:
            return r.failed("two_stage", "Each chunk should still carry its \"rerank\" score: return what rerank gives you.")
        r.passed("two_stage", "Two stages: a fast search casts a wide net, a slow careful model picks from it. Many large search systems work in stages like these.")
    r.task("two_stage", check)
