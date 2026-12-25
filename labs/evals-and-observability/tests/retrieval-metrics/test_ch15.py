"""Chapter 15: the four retrieval metrics on hand-made rankings, then retrieval.json for both chunkings against the
reference (query embeddings from the replay server)."""
import json
import os
import subprocess
import sys

import r
import reference15 as ref


def same(got, want) -> bool:
    """Equal up to the last rounded place."""
    return isinstance(got, dict) and all(isinstance(got.get(k), (int, float)) and abs(got[k] - v) <= 0.0011 for k, v in want.items())


def test_retrieval_scores():
    def check():
        import retrieval as mine
        ranked, relevant = ["a", "b", "c", "d"], ["b", "d"]
        cases = [("recall_at_k", (ranked, relevant), 0.5), ("precision_at_k", (ranked, relevant), 1 / 3),
                 ("reciprocal_rank", (ranked, relevant), 0.5), ("ndcg_at_k", (ranked, relevant), (1 / 1.585) / (1 + 1 / 1.585)),
                 ("reciprocal_rank", (ranked, ["d"]), 0.25), ("reciprocal_rank", (["x", "y"], ["z"]), 0.0), ("ndcg_at_k", (["x", "y"], ["z"]), 0.0), ("recall_at_k", (ranked, relevant, 1), 0.0),
                 ("precision_at_k", (ranked, relevant, 2), 0.5), ("precision_at_k", (["b"], relevant, 3), 1 / 3), ("recall_at_k", (["a", "b", "c", "d"], ["a", "b", "c", "d"]), 0.75),
                 ("ndcg_at_k", (["a", "b", "c", "d"], ["a", "b", "c", "d"]), 1.0)]
        for name, args, want in cases:
            try:
                got = getattr(mine, name)(*args)
            except (ZeroDivisionError, ValueError, StopIteration) as e:
                got = f"{type(e).__name__}: {e}"
            if not isinstance(got, (int, float)) or abs(got - want) > 0.002:
                shown = f"the ranking {args[0]}, right sections {args[1]}" + (f", k = {args[2]}" if len(args) > 2 else ", k = 3" if name != "reciprocal_rank" else "")
                more = (" Three places cannot hold more than three right sections, so this ranking is already the best possible one." if name == "ndcg_at_k" and want == 1.0 else
                        " Precision divides by k, also when the search brought fewer than k." if name == "precision_at_k" and len(args[0]) < 3 else
                        " It looks at the whole ranking, not only at the first three places." if name == "reciprocal_rank" and want == 0.25 else
                        " Nothing right was found: that is 0, not an error." if want == 0.0 and isinstance(got, str) else "")
                return r.failed("retrieval_scores", f"{name} is off for {shown}.{more}", round(want, 3), got)
        if os.path.exists("retrieval.json"):
            os.remove("retrieval.json")
        p = subprocess.run([sys.executable, "retrieval.py"], capture_output=True, text=True, timeout=180)
        if not os.path.exists("retrieval.json"):
            return r.failed("retrieval_scores", "retrieval.py wrote no retrieval.json: " + r.said(p))
        got = json.load(open("retrieval.json"))
        from ledgerline import agent, handbook
        want = ref.evaluate(agent.client(), handbook.load_index("handbook_index.json"))
        if not isinstance(got.get("sections"), dict) or any(k not in got["sections"] for k in want):
            return r.failed("retrieval_scores", "your four functions are right. evaluate() returns a dict with the keys recall@3, precision@3, mrr and ndcg@3.", list(want),
                            list(got["sections"]) if isinstance(got.get("sections"), dict) else got.get("sections"))
        if not same(got.get("sections"), want):
            order = ["e", "d", "c", "b", "a"]
            if list(mine.dedupe(list(order)) or []) != order:
                return r.failed("retrieval_scores", "your four functions are right, but dedupe() mixes up a ranking that has no repeats. It belongs to the next task: the sections keep their order.",
                                order, mine.dedupe(list(order)))
            return r.failed("retrieval_scores", "your four functions are right, but \"sections\" is off: rank every question with ranking(), then dedupe(), and average "
                            "each measure over all 36 questions.",
                            want, got.get("sections"))
        if r.unrounded(got["sections"]) is not None:
            return r.failed("retrieval_scores", "all numbers are right. evaluate() returns the averages rounded to 3 places.", want, got["sections"])
        r.passed("retrieval_scores", f"Whole sections: recall@3 {want['recall@3']}, MRR {want['mrr']}, nDCG@3 {want['ndcg@3']}. Precision@3 is "
                 f"{want['precision@3']}: most questions have one right section, so even a perfect search would reach only 0.389.")
    r.task("retrieval_scores", check)


def test_chunking_compare():
    def check():
        import retrieval as mine
        for ranked, want in ((["b", "a", "b", "c", "a"], ["b", "a", "c"]), (["a"], ["a"]), ([], [])):
            g = mine.dedupe(list(ranked))
            if list(g or []) != want:
                return r.failed("chunking_compare", f"dedupe({ranked}) keeps each section once, at the first place where it appears.", want, g)
        if os.path.exists("retrieval.json"):
            os.remove("retrieval.json")
        p = subprocess.run([sys.executable, "retrieval.py"], capture_output=True, text=True, timeout=180)
        if not os.path.exists("retrieval.json"):
            return r.failed("chunking_compare", "retrieval.py wrote no retrieval.json: " + r.said(p))
        got = json.load(open("retrieval.json"))
        from ledgerline import agent, handbook
        client = agent.client()
        if not same(got.get("sections"), ref.evaluate(client, handbook.load_index("handbook_index.json"))):
            return r.failed("chunking_compare", "dedupe() is right. Both chunkings are scored with your four measures and evaluate(), and these are not right yet: finish the task \"score the search\" first.")
        want = ref.evaluate(client, handbook.load_index("sentence_index.json"))
        if not same(got.get("sentences"), want):
            return r.failed("chunking_compare", "dedupe() is right, but \"sentences\" is off: evaluate() has to pass every ranking through it, before the four measures.", want, got.get("sentences"))
        sec = got["sections"]
        r.passed("chunking_compare", f"Sentence chunks: recall@3 {want['recall@3']} against {sec['recall@3']}, but MRR {want['mrr']} against "
                 f"{sec['mrr']}: they find a little more and rank it lower. Neither index brings \"What Ledgerline will not do\" into the first three for the backdating request.")
    r.task("chunking_compare", check)
