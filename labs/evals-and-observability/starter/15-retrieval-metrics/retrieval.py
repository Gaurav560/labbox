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
    # TODO (task retrieval_scores): recall@k: how many of the right sections made it into the first k?
    return 0.0


def precision_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    # TODO (task retrieval_scores): precision@k: how much of the first k is useful?
    return 0.0


def reciprocal_rank(ranked: list[str], relevant: list[str]) -> float:
    # TODO (task retrieval_scores): the reciprocal rank: how high up is the first right section?
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: list[str], k: int = K) -> float:
    # TODO (task retrieval_scores): nDCG@k: the discounted gain of this ranking, over that of the best ranking possible in k places.
    return 0.0


def dedupe(sections: list[str]) -> list[str]:
    # TODO (task chunking_compare): several sentences of one section are one result, at the place of the best of them.
    return sections


def evaluate(client, index: list[dict]) -> dict:
    # TODO (task retrieval_scores): rank every question of SET in this index, and return the averages of the four measures, under
    # TODO (task retrieval_scores): the names that the lesson gives. Pass each ranking through dedupe(), which the next task writes.
    return {}


if __name__ == "__main__":
    client = agent.client()
    result = {"sections": evaluate(client, handbook.load_index("handbook_index.json")),
              "sentences": evaluate(client, handbook.load_index("sentence_index.json"))}
    json.dump(result, open("retrieval.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
