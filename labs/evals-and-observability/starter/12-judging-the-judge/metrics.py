"""How good is a judge? Its verdicts against the human labels of the judge set, per split. Pass is the positive class:
TPR is the share of answers people passed that the judge passed too; TNR the share people failed that the judge failed.
A verdict that is neither pass nor fail ("unknown") counts against the judge both ways.

  python metrics.py          the team's first judge, from its recorded verdicts
"""
import json

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}


def judge_metrics(verdicts: dict[str, str], ids: list[str]) -> dict:
    """verdicts: id -> the judge's verdict; ids: the answers to measure on."""
    # TODO (task judge_metrics): compare the judge's verdicts with the expert's labels in ITEMS, for these ids only. Return the
    # TODO (task judge_metrics): five numbers of the lesson's table. The example with ten answers shows what each one counts.
    return {}


if __name__ == "__main__":
    first = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/first_judge_on_judge_set.jsonl"))}
    result = {split: judge_metrics(first, sorted(i for i, x in ITEMS.items() if x["split"] == split)) for split in ("train", "dev")}
    json.dump(result, open("judge_metrics.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
