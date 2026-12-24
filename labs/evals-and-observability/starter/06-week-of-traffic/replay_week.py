"""Replay the recorded week through Ledgerline with tracing on, so every conversation reaches the Collector (and Phoenix).
Start the replay server and the Collector first. It takes about three minutes: every answer takes as long as it really took.

  LEDGERLINE_CAPTURE_CONTENT=1 python replay_week.py
"""
import json
import os
import tempfile
from multiprocessing import Process


def run(part: list[dict]) -> None:
    from ledgerline import telemetry
    provider = telemetry.setup()
    from ledgerline.agent import Ledgerline
    for c in part:
        os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")  # each conversation starts from the same books
        bot = Ledgerline()
        for turn in c["turns"]:
            bot.answer(c["conversation_id"], c["trader_id"], turn)
    provider.shutdown()


if __name__ == "__main__":
    week = json.load(open("/opt/ledgerline/week.json"))
    workers = [Process(target=run, args=(week[i::6],)) for i in range(6)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    print(len(week), "conversations replayed")
