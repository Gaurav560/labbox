"""Letting the model use Deccan Shield's systems: one tool, get_policy, and the loop that runs it.
Run it with: python agent.py"""
import json
import os
import sqlite3

from openai import OpenAI

MODEL = "ai-chat"  # the gateway's name for the model (gpt-6-luna here); the gateway holds the real key
SYSTEM = (
    "You help Deccan Shield's adjusters. Use the get_policy tool to look up a policy before saying anything about it. "
    "Answer in at most three sentences."
)


def client():
    return OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"], timeout=60, max_retries=2)


def get_policy(policy_no, path="data/claimdesk.db"):
    """The policy as a dict, or None if there is no such policy."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM policies WHERE policy_no = ?", (policy_no,)).fetchone()
    con.close()
    return dict(row) if row else None


# TODO (task policy_tool): describe one tool to the model, get_policy, with one required text parameter, policy_no.
# This description is all that the model sees. Tell it what comes back (which facts, in which units) and what a policy
# number looks like.
TOOLS = []


def run_tool(name, arguments):
    """Runs the tool the model asked for and returns its result as a JSON string (what goes back to the model)."""
    # TODO (task policy_tool): the model sends the name of a tool, and its arguments as JSON text. For get_policy, give
    # back the policy as JSON text, or an error that names the number when there is no such policy. For any other name,
    # give back an error and run nothing.
    return json.dumps({"error": "not written yet"})


def run_agent(question, openai=None, max_turns=4):
    """(answer, calls): asks the model; while it asks for tools, runs them and gives back the results; calls is the
    list of (tool name, arguments) in order. After max_turns model calls without an answer, it stops and says so."""
    # TODO (task tool_loop): a conversation that grows. It starts with SYSTEM and the question, and every call offers
    # TOOLS. A message without tool calls is the answer. When the model asks for tools, its own message and one tool
    # message for each call join the conversation, you write each call down in a list, and the model is asked again.
    # After max_turns model calls without an answer, stop and say so, with the real number:
    #   Stopped after 4 model calls without an answer.
    return "", []


if __name__ == "__main__":
    for q in ["Is policy DS-POL-40185 in force on 4 October 2026, and what is its deductible?",
              "Who holds policy DS-POL-99999?"]:
        answer, calls = run_agent(q)
        print("Q:", q)
        print("   tool calls:", calls)
        print("   answer:", answer)
