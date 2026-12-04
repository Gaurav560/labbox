"""The one run on the test split: freeze your judge (its instructions, by hash), run it on the first 30 test answers with
the real model (about 21,000 tokens of your daily budget), and measure it. Change the judge after this, and the test
split no longer tells you anything new about it.

  python test_run.py
"""
import hashlib
import json
import os

from openai import OpenAI

import judge
from metrics import ITEMS, judge_metrics

TEST = sorted(i for i, x in ITEMS.items() if x["split"] == "test")[:30]


def main():
    frozen = hashlib.sha256(judge.SYSTEM.encode("utf-8")).hexdigest()
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])
    verdicts = {}
    with open("verdicts_test.jsonl", "w") as out:
        for i in TEST:
            reply = client.chat.completions.create(model="lab-chat", messages=judge.build_messages(ITEMS[i]), temperature=0,
                                                   response_format={"type": "json_object"})
            row = {"id": i, **judge.parse(reply.choices[0].message.content)}
            verdicts[i] = row["verdict"]
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    result = {"prompt_sha256": frozen, **judge_metrics(verdicts, TEST)}
    json.dump(result, open("test_metrics.json", "w"), indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
