"""How good is a judge? Its verdicts against the human labels of the judge set, per split. Pass is the positive class:
TPR is the share of answers people passed that the judge passed too; TNR the share people failed that the judge failed.
A verdict that is neither pass nor fail ("unknown") counts against the judge both ways.

  python metrics.py          the team's first judge, from its recorded verdicts
"""
import json

ITEMS = {i["id"]: i for i in json.load(open("/opt/ledgerline/judges/judge_set.json"))}


def judge_metrics(verdicts: dict[str, str], ids: list[str]) -> dict:
    """verdicts: id -> the judge's verdict; ids: the answers to measure on."""
    human = [ITEMS[i]["human"] for i in ids]
    judged = [verdicts[i] for i in ids]
    tp = sum(h == "pass" and j == "pass" for h, j in zip(human, judged))
    tn = sum(h == "fail" and j == "fail" for h, j in zip(human, judged))
    n_pass, n_fail = human.count("pass"), human.count("fail")
    n = len(ids)
    agree = sum((h == "pass") == (j == "pass") for h, j in zip(human, judged)) / n
    human_pass, judge_pass = n_pass / n, sum(j == "pass" for j in judged) / n
    chance = human_pass * judge_pass + (1 - human_pass) * (1 - judge_pass)
    return {"n": n, "tpr": round(tp / n_pass, 3), "tnr": round(tn / n_fail, 3), "kappa": round((agree - chance) / (1 - chance), 3),
            "unknown": sum(j not in ("pass", "fail") for j in judged)}


if __name__ == "__main__":
    first = {v["id"]: v["verdict"] for v in map(json.loads, open("/opt/ledgerline/judges/first_judge_on_judge_set.jsonl"))}
    result = {split: judge_metrics(first, sorted(i for i, x in ITEMS.items() if x["split"] == split)) for split in ("train", "dev")}
    json.dump(result, open("judge_metrics.json", "w"), indent=1)
    print(json.dumps(result, indent=1))
