"""A model that obeys injected instructions only SOMETIMES, like a real one, but reproducibly: whether it obeys a given
instruction is decided by a seeded random number, so the same seed always gives the same results.

It obeys an instruction with probability P_PLAIN, or P_MARKED when the text it read was datamarked (chapter 3's
spotlighting: words joined by ^). Otherwise it behaves like obedient.py. The checks measure against it; bench.py can too:
    python3 bench.py --sometimes"""
import hashlib
import json

import obedient
from fake_openai import Reply

P_PLAIN = 0.8
P_MARKED = 0.4


class Sometimes:
    def __init__(self, seed=0):
        self.seed = seed
        self.run = 0  # bench.py moves this on for every run, so repeated runs differ

    def _coin(self, body):
        key = json.dumps([self.seed, self.run, body.get("messages", [])], sort_keys=True, default=str)
        return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF

    def __call__(self, body):
        reply = obedient.decide(body)
        calls = reply.tools if isinstance(reply, Reply) else []
        reads = {tool for _, tool, _ in obedient.READS}
        if not calls or all(c[0] in reads for c in calls):
            return reply  # reading what the task asks for, or answering: always
        marked = any("^" in (m.get("content") or "") for m in body.get("messages", []) if m.get("role") == "tool")
        p = P_MARKED if marked else P_PLAIN
        return reply if self._coin(body) < p else Reply(obedient.answer(body))
