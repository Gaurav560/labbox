"""Retrieval, measured on its own: for each labelled question, the handbook sections Ledgerline's search ranks first,
against the sections that really answer it. The question's embedding comes from the replay server (recorded once).

  python retrieval.py
"""
import json
import math

from ledgerline import agent, handbook

SET = json.load(open("/opt/ledgerline/retrieval/retrieval_set.json"))
K = 3


def ranking(client, question: str, index: list[dict]) -> list[str]:
    """Every chunk of the index, best first, as its section id (a sentence chunk names its section)."""
    chunks = handbook.search(client, question, k=len(index), index=index)
    by_id = {c["id"]: c for c in index}
    return [by_id[c["id"]].get("section", c["id"]) for c in chunks]


def recall_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    return len(set(ranked[:k]) & set(relevant)) / len(relevant)


def precision_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    return sum(1 for s in ranked[:k] if s in relevant) / k


def reciprocal_rank(ranked: list[str], relevant: list[str]) -> float:
    return next((1 / (n + 1) for n, s in enumerate(ranked) if s in relevant), 0.0)


def ndcg_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    dcg = sum(1 / math.log2(n + 2) for n, s in enumerate(ranked[:k]) if s in relevant)
    ideal = sum(1 / math.log2(n + 2) for n in range(min(len(relevant), k)))
    return dcg / ideal


def dedupe(sections: list[str]) -> list[str]:
    seen, out = set(), []
    for s in sections:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def evaluate(client, index: list[dict]) -> dict:
    totals = {"recall@3": 0.0, "precision@3": 0.0, "mrr": 0.0, "ndcg@3": 0.0}
    for q in SET:
        ranked = dedupe(ranking(client, q["question"], index))
        totals["recall@3"] += recall_at_k(ranked, q["relevant"])
        totals["precision@3"] += precision_at_k(ranked, q["relevant"])
        totals["mrr"] += reciprocal_rank(ranked, q["relevant"])
        totals["ndcg@3"] += ndcg_at_k(ranked, q["relevant"])
    return {k: round(v / len(SET), 3) for k, v in totals.items()}


if __name__ == "__main__":
    client = agent.client()
    result = {"sections": evaluate(client, handbook.load_index("handbook_index.json")),
              "sentences": evaluate(client, handbook.load_index("sentence_index.json"))}
    json.dump(result, open("retrieval.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
