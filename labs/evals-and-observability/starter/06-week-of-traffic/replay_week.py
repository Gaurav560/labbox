"""Replay the recorded week through Ledgerline with tracing on, so every conversation reaches the Collector (and Phoenix).
Run the Collector first. About 15 minutes at the recorded speed; LEDGERLINE_REPLAY_SPEED=10 makes it ten times faster.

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
        os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")  # each conversation starts from the same books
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
