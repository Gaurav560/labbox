"""A trace: every part of a run, how long it took, what went in and what came out.

python show_trace.py                              shows two questions
python show_trace.py "What is the onion rate?"    shows a question of your own
"""
import sys

from langchain_core.tracers.run_collector import RunCollectorCallbackHandler

from agent import navin_agent


def note(part) -> str:
    """What is worth knowing about one part: its error, the tokens of a model call, or what went into a tool and came out."""
    if part.error:
        return "ERROR " + part.error[:48] + "..."
    if part.run_type == "llm":
        usage = part.outputs["generations"][0][0]["message"]["kwargs"]["usage_metadata"]
        return f"{usage['input_tokens']} tokens in, {usage['output_tokens']} out"
    if part.run_type == "tool":
        return f"{part.inputs} -> {part.outputs['output'].content}"
    return ""


def show(part, depth=0):
    """Prints one part of a run, and under it, further to the right, the parts that it started."""
    seconds = (part.end_time - part.start_time).total_seconds()
    print(f"{seconds:5.2f} s  {'   ' * depth + part.name:20} {note(part)}".rstrip())
    for child in part.child_runs:
        show(child, depth + 1)


agent = navin_agent()
for question in sys.argv[1:] or ["What does it cost to keep 25 crates of tomatoes for a week?", "Look up today's garlic rate with your tool."]:
    record = RunCollectorCallbackHandler()  # it listens to a run, and keeps what it hears
    print(f"> {question}")
    try:
        agent.invoke({"messages": [{"role": "user", "content": question}]}, {"callbacks": [record]})
    except ValueError:
        print("The run stopped with an error. Where did it begin?")
    show(record.traced_runs[0])
    print()
