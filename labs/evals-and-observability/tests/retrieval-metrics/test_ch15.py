"""Chapter 15: the four retrieval metrics on hand-made rankings, then retrieval.json for both chunkings against the
reference (query embeddings from the replay server)."""
import json
import os
import subprocess
import sys

import r
import reference15 as ref


def test_retrieval_scores():
    def check():
        import retrieval as mine
        ranked, relevant = ["a", "b", "c", "d"], ["b", "d"]
        cases = [("recall_at_k", (ranked, relevant), 0.5), ("precision_at_k", (ranked, relevant), 1 / 3),
                 ("reciprocal_rank", (ranked, relevant), 0.5), ("ndcg_at_k", (ranked, relevant), (1 / 1.585) / (1 + 1 / 1.585)),
                 ("reciprocal_rank", (["x", "y"], ["z"]), 0.0)]
        for name, args, want in cases:
            got = getattr(mine, name)(*args)
            if abs(got - want) > 0.002:
                return r.failed("retrieval_scores", f"{name}{args} should be {want:.3f}.", round(want, 3), got)
        if os.path.exists("retrieval.json"):
            os.remove("retrieval.json")
        p = subprocess.run([sys.executable, "retrieval.py"], capture_output=True, text=True, timeout=180)
        if not os.path.exists("retrieval.json"):
            return r.failed("retrieval_scores", "retrieval.py wrote no retrieval.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("retrieval.json"))
        from ledgerline import agent, handbook
        want = ref.evaluate(agent.client(), handbook.load_index("handbook_index.json"))
        if got.get("sections") != want:
            return r.failed("retrieval_scores", "\"sections\": average each metric over the 36 questions, ranking with ranking() then dedupe().",
                            want, got.get("sections"))
        r.passed("retrieval_scores", f"Whole sections: recall@3 {want['recall@3']}, MRR {want['mrr']}, nDCG@3 {want['ndcg@3']}. Precision@3 is "
                 f"{want['precision@3']} because most questions have one right section: it cannot go above about a third.")
    r.task("retrieval_scores", check)


def test_chunking_compare():
    def check():
        import retrieval as mine
        if mine.dedupe(["a", "b", "a", "c", "b"]) != ["a", "b", "c"]:
            return r.failed("chunking_compare", "dedupe keeps each section once, at its first position.", ["a", "b", "c"], mine.dedupe(["a", "b", "a", "c", "b"]))
        if not os.path.exists("retrieval.json"):
            subprocess.run([sys.executable, "retrieval.py"], capture_output=True, text=True, timeout=180)
        got = json.load(open("retrieval.json")) if os.path.exists("retrieval.json") else {}
        from ledgerline import agent, handbook
        want = ref.evaluate(agent.client(), handbook.load_index("sentence_index.json"))
        if got.get("sentences") != want:
            return r.failed("chunking_compare", "\"sentences\": the same metrics over the sentence index, each section counted once.", want, got.get("sentences"))
        sec = got["sections"]
        r.passed("chunking_compare", f"Sentence chunks: recall@3 {want['recall@3']} against {sec['recall@3']}, but MRR {want['mrr']} against "
                 f"{sec['mrr']}: they find a little more and rank it lower. Neither finds the section for backdating an invoice.")
    r.task("chunking_compare", check)
