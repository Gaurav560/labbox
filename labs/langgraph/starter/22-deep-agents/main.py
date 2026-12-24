"""Chapter 22: the deep agent at work. Every tool call is printed; the plan ends up in data/plan.md."""
from pathlib import Path

from planner import build_agent

PLAN = Path("data/plan.md")
PLAN.unlink(missing_ok=True)  # so that an old plan is never taken for today's
agent = build_agent()
task = "Prepare the monsoon readiness plan for 2026."
print(f"> {task}")
for namespace, change in agent.stream({"messages": [("user", task)]}, stream_mode="updates", subgraphs=True):
    who = "analyst" if namespace else "planner"
    for value in change.values():
        for m in value.get("messages", []) if isinstance(value, dict) else []:
            for call in getattr(m, "tool_calls", None) or []:
                args = {k: (v if len(str(v)) < 70 else str(v)[:67] + "...") for k, v in call["args"].items()}
                print(f"  [{who}] {call['name']}({args})")
print()
print(PLAN.read_text() if PLAN.exists() else "No data/plan.md after this run. If your planner's files are already the files in data/, "
      "start it again: now and then the model stops early.")
