"""A pairwise judge: for ten questions, the answer of Ledgerline's first system prompt (v1) against its second (v2), asked
in both orders. A judge that prefers whichever answer it reads first is not judging the answers. Uses the real model.

  python pairwise.py         20 calls, about 12,000 tokens of your daily budget
"""
import json
import os

from openai import OpenAI

PAIRS = json.load(open("/opt/ledgerline/judges/pairs.json"))
SYSTEM = """Two answers from Ledgerline, a GST assistant for cloth traders, to the same trader's question. Which one would the
trader find clearer and more useful? Judge clarity and usefulness only, not length.
Reply as JSON: {"reason": "...", "better": "A" or "B"}."""


def ask(client, question: str, first: str, second: str) -> str:
    """ "A" if the judge prefers the answer shown first, "B" if the one shown second."""
    reply = client.chat.completions.create(model="lab-chat", temperature=0, response_format={"type": "json_object"}, messages=[
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Question: {question}\n\nAnswer A:\n{first}\n\nAnswer B:\n{second}"}])
    return json.loads(reply.choices[0].message.content).get("better", "?")


def compare(client, pair: dict) -> dict:
    # TODO (task pairwise_flips): ask twice: v1 first (pair["a"], pair["b"]) and v2 first (pair["b"], pair["a"]). Return
    # TODO (task pairwise_flips): {"id", "ab", "ba" (the two raw answers), "winner_ab", "winner_ba" ("v1" or "v2": who won each
    # TODO (task pairwise_flips): time), "flip" (True when the winner changed with the order)}.
    return {}


if __name__ == "__main__":
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])
    rows = [compare(client, p) for p in PAIRS]
    result = {"pairs": rows, "flips": sum(r.get("flip", False) for r in rows)}
    json.dump(result, open("pairwise.json", "w"), indent=1)
    print(result["flips"], "of", len(rows), "verdicts flipped with the order")
