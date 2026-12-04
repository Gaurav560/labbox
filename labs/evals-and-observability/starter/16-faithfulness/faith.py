"""Faithfulness with Ragas: what share of an answer's claims the retrieved context supports. Ragas asks a model to split
the answer into claims, then to check each claim against the context: two calls per answer, here served by the replay
server (recorded once with gpt-4o-mini).

  python faith.py
"""
import asyncio
import json
import os

from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness

ITEMS = json.load(open("/opt/ledgerline/faithfulness/items.json"))


async def score_all() -> dict[str, float]:
    # TODO (task faithfulness_score): an AsyncOpenAI client on LEDGERLINE_MODEL_URL (api_key "replay"), a Faithfulness metric
    # TODO (task faithfulness_score): with llm_factory("lab-chat", client=client); then, one item at a time, await
    # TODO (task faithfulness_score): metric.ascore(user_input=question, response=answer, retrieved_contexts=contexts) and
    # TODO (task faithfulness_score): keep round(float(result.value), 3) by id.
    return {}


if __name__ == "__main__":
    scores = asyncio.run(score_all())
    json.dump(scores, open("faithfulness.json", "w"), indent=1)
    for item in ITEMS:
        print(item["id"], item["expert"], scores.get(item["id"]))
