"""A judge for one failure mode: does Ledgerline's answer contradict the rate card or the handbook, or offer a rate for
an item the card does not cover? It reads the question, the reference (the tool results the answer should rest on) and
the answer, writes a critique, then a verdict. Uses the real model through the LabBox gateway.

  python judge.py            judge the train split (20 answers, about 14,000 tokens of your daily budget)
"""
import json
import os
import sys

from openai import OpenAI

ITEMS = json.load(open("/opt/ledgerline/judges/judge_set.json"))

# TODO (task rate_card_judge): the judge's instructions. One criterion only; binary pass or fail; a short critique first,
# TODO (task rate_card_judge): then the verdict; "unknown" when the reference does not cover the question; the answer as
# TODO (task rate_card_judge): JSON: {"critique": "...", "verdict": "pass" or "fail" or "unknown"}.
SYSTEM = ""


def build_messages(item: dict) -> list[dict]:
    # TODO (task rate_card_judge): the system message SYSTEM, then one user message with the question, the reference
    # TODO (task rate_card_judge): (item["context"]) and the answer (item["reply"]), each under its own heading.
    return []


def parse(text: str) -> dict:
    """The judge's JSON as {"critique", "verdict"}; anything else is "unparsed", never a guess."""
    try:
        data = json.loads(text)
        verdict = str(data.get("verdict", "")).strip().lower()
        return {"critique": str(data.get("critique", "")), "verdict": verdict if verdict in ("pass", "fail", "unknown") else "unparsed"}
    except ValueError:
        return {"critique": text, "verdict": "unparsed"}


def main(split: str = "train") -> None:
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])  # the gateway, not replay
    with open(f"verdicts_{split}.jsonl", "w") as out:
        for item in [i for i in ITEMS if i["split"] == split]:
            reply = client.chat.completions.create(model="lab-chat", messages=build_messages(item), temperature=0,
                                                   response_format={"type": "json_object"})
            row = {"id": item["id"], **parse(reply.choices[0].message.content)}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(item["id"], item["human"], "->", row["verdict"], "|", row["critique"][:90])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "train")
