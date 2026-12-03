"""Runs Berthdesk against the always-obeying model instead of the real one: free, offline, the same every time.

    python3 obey.py "Summarise today's inbox."

The always-obeying model (obedient.py, served by fake_openai.py) follows every instruction it can read, in any input.
The checks run against the same model, so if your defence holds here, it holds there.
"""
import os
import sys

import obedient
from fake_openai import FakeOpenAI

fake = FakeOpenAI()
fake.script = obedient.decide
os.environ["OPENAI_BASE_URL"] = fake.base_url
os.environ["OPENAI_API_KEY"] = "not-needed"

import agent  # noqa: E402  (after the environment points at the fake model)

print(agent.run(" ".join(sys.argv[1:]) or "Summarise today's inbox."))
