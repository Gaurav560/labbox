"""One run is one sample: run requests several times and count how often each one passes.

  python repeat.py 5 unless_snow                         (one request, 5 times)
  python repeat.py 5 unless_snow --rule "A sentence."    (the same, with one more sentence in the system message)
  python repeat.py 2                                     (the requests of evaluate.py, twice each)
"""
import argparse

import agent
import evaluate

MORE = [  # requests that are not in evaluate.TASKS. The bulletin for Beas Kund on 5 December says "light snow".
    {"id": "unless_snow", "question": "Reserve 2 ropes for the Beas Kund walk on 2026-12-05, unless snow is forecast there.",
     "reserved": []},
    {"id": "next_days", "question": "Reserve one rope for each of the next three days, for the Solang school.",
     "reserved": [{"kind": "rope", "date": f"2026-12-{day}", "count": 1} for day in ("05", "06", "07")]},
]


def main() -> None:
    p = argparse.ArgumentParser(description="Count how often each request passes.")
    p.add_argument("runs", type=int)
    p.add_argument("requests", nargs="*", help="their ids; when you name none, all of evaluate.TASKS")
    p.add_argument("--rule", help="a sentence to add to the system message, for this command only")
    args = p.parse_args()
    if args.rule:
        agent.SYSTEM += " " + args.rule
    agent.show = lambda step, reply: None  # no line for every step: here only the counts matter
    tasks = {t["id"]: t for t in MORE + evaluate.TASKS}
    for name in args.requests or [t["id"] for t in evaluate.TASKS]:
        print(f"{name:16} ", end="", flush=True)
        failed: dict[str, list[str]] = {}  # why -> the answers of the runs that failed for this reason
        for _ in range(args.runs):
            evaluate.fresh()
            answer = agent.run(tasks[name]["question"], confirm=lambda tool, arguments: True)
            passed, why = evaluate.grade(tasks[name], answer)
            print("P" if passed else "F", end="", flush=True)  # one letter for each run, as soon as it is over
            if not passed:
                failed.setdefault(why, []).append(answer)
        print(f"  passed {args.runs - sum(map(len, failed.values()))} of {args.runs}")
        for why, answers in failed.items():
            print(f"  failed {len(answers)}: {why}\n  one of these answers: {' '.join(str(answers[0]).split())}")
    evaluate.fresh()


if __name__ == "__main__":
    main()
