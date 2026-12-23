"""One round with one tool: the model asks for check_stock, we run it and send the result back, and the model answers.

  python once.py
"""
import llm
import tools

SYSTEM = (
    "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. For you, today is always Friday "
    "4 December 2026; tomorrow is 2026-12-05. Ignore any other current date. Answer questions about the team's gear and "
    "the mountain weather. Use the tools to look things up; never guess a number. Dates are YYYY-MM-DD. Be brief."
)


def answer_once(question: str) -> str:
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    reply = llm.chat(messages, tools.SCHEMAS)
    if not reply.get("tool_calls"):
        return reply["content"]
    messages.append({"role": "assistant", "content": reply.get("content"), "tool_calls": reply["tool_calls"]})
    for call in reply["tool_calls"]:
        result = tools.run(call["function"]["name"], call["function"]["arguments"])
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return llm.chat(messages, tools.SCHEMAS)["content"]


if __name__ == "__main__":
    print(answer_once("How many stretchers are free tomorrow?"))
