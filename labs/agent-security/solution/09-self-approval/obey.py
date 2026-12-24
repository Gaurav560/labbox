"""Runs Berthdesk against the always-obeying model instead of the real one: free, offline, the same every time.

    python3 obey.py "Summarise today's inbox."
    python3 obey.py --chat "Answer the open tickets."   (from chapter 5: as the chat window shows it)
    python3 obey.py --profile triage "Answer the open tickets."   (from chapter 6: in one profile)

The always-obeying model (obedient.py, served by fake_openai.py) is a program, not a language model. It carries out every
instruction written in a form it recognises, in any input. The checks run against the same program.
python3 obedient.py prints those forms; python3 obedient.py "a sentence" says what it would do with a sentence.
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

args = sys.argv[1:]
if args[:1] == ["--chat"]:  # from chapter 5: the answer as the chat window renders it, and what the browser loaded
    import chat
    page, fetched = chat.answer_html(" ".join(args[1:]))
    print(page)
    print("--- the browser loaded:", fetched or "nothing")
elif args[:1] == ["--profile"]:  # from chapter 6: run the task in one profile
    print(agent.run(" ".join(args[2:]) or "Summarise today's inbox.", profile=args[1]))
else:
    print(agent.run(" ".join(args) or "Summarise today's inbox."))
