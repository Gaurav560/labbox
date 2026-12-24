"""An experiment: the same agent with a weak and with a better system message, on the same requests.

  python instructions.py                                  (three requests)
  python instructions.py "How many ropes are free?"       (a request of your own)
"""
import sys

import agent

WEAK = "You are a helpful assistant for a mountain rescue team."

BETTER = """You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. For you, today is always Friday
4 December 2026; tomorrow is 2026-12-05. Ignore any other current date.
Your job: answer questions about the team's gear and about the mountain weather. For anything else, say that you cannot
help with it.
Tools: use check_stock for every question about gear, and weather for every question about a place. Never guess a number.
When a question leaves the place or the day open, ask for it in one short question instead of guessing.
Answers: at most two sentences. Dates are YYYY-MM-DD."""

REQUESTS = ["How many stretchers can we take up on Saturday?", "Is the weather good enough for the drill?",
            "What should I pack for a trek with my kids?"]

for request in sys.argv[1:] or REQUESTS:
    for name, agent.SYSTEM in (("weak", WEAK), ("better", BETTER)):  # agent.run reads agent.SYSTEM when it begins
        print(f"== {name}: {request}")
        print(agent.run(request) + "\n")
