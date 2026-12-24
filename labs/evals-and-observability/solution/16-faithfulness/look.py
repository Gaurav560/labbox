"""What the model answered to Ragas's two calls for one of the ten answers: every claim with its verdict (1 supported,
0 not) and the reason. It only reads the recordings that the replay server plays back.

  python look.py c112
"""
import json
import sys

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/faithfulness/items.json"))}
RECORDINGS = "/opt/ledgerline/corpus/week_v2.jsonl"


def ragas_calls() -> list[tuple[str, list]]:
    """(text of the request, list in the answer) of every recorded call that Ragas made."""
    calls = []
    for line in open(RECORDINGS):
        call = json.loads(line)
        content = (call["response"].get("choices") or [{}])[0].get("message", {}).get("content") or ""
        if '"statements"' in content:
            calls.append((call["request"]["messages"][-1]["content"], json.loads(content)["statements"]))
    return calls


def verdicts(item: dict) -> list[dict]:
    """The second call's answer for this item: [{"statement", "reason", "verdict"}, ...]."""
    calls = ragas_calls()
    answer = json.dumps(item["answer"], ensure_ascii=False)
    claims = next(found for text, found in calls if answer in text and isinstance(found[0], str))
    context = json.dumps(item["contexts"][0], ensure_ascii=False)[1:-1]
    return next(found for text, found in calls
                if isinstance(found[0], dict) and context in text and [v["statement"] for v in found] == claims)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ITEMS:
        sys.exit("give one of these ids: " + ", ".join(ITEMS))
    item = ITEMS[sys.argv[1]]
    print("question:", item["question"])
    print("answer:  ", item["answer"])
    for v in verdicts(item):
        print(f"\n{v['verdict']}  {v['statement']}\n   {v['reason']}")
