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
    # TODO (task retrieval_scores): the share of the relevant sections found in the first k.
    return 0.0


def precision_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    # TODO (task retrieval_scores): the share of the first k that are relevant.
    return 0.0


def reciprocal_rank(ranked: list[str], relevant: list[str]) -> float:
    # TODO (task retrieval_scores): 1 / the position (from 1) of the first relevant section; 0 if there is none.
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    # TODO (task retrieval_scores): DCG = sum over the first k of (1 if relevant) / log2(position + 1); divide by the best
    # TODO (task retrieval_scores): possible DCG, with min(len(relevant), k) relevant sections at the top.
    return 0.0


def dedupe(sections: list[str]) -> list[str]:
    # TODO (task chunking_compare): each section once, at its first (best) position: sentence chunks of one section count
    # TODO (task chunking_compare): as one result, or one long section would fill the whole top k.
    return sections


def evaluate(client, index: list[dict]) -> dict:
    # TODO (task retrieval_scores): for each question of SET, rank with ranking() then dedupe(); average the four metrics over
    # TODO (task retrieval_scores): the questions: {"recall@3", "precision@3", "mrr", "ndcg@3"}, each rounded to 3 places.
    return {}


if __name__ == "__main__":
    client = agent.client()
    result = {"sections": evaluate(client, handbook.load_index("handbook_index.json")),
              "sentences": evaluate(client, handbook.load_index("sentence_index.json"))}
    json.dump(result, open("retrieval.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
