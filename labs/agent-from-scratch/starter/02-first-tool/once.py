"""One round with one tool: the model asks for check_stock, we run it and send the result back, and the model answers.

  python once.py
"""
import llm
import tools

SYSTEM = (
    "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. Today is Friday 4 December 2026. "
    "Answer questions about the team's gear and the mountain weather. Use the tools to look things up; never guess a "
    "number. Dates are YYYY-MM-DD. Be brief."
)


def answer_once(question: str) -> str:
    # TODO (task one_round): messages = the system message and the question. reply = llm.chat(messages, tools.SCHEMAS).
    # TODO (task one_round): No "tool_calls" in the reply: return its content. Otherwise append the assistant message
    # TODO (task one_round): ({"role": "assistant", "content": ..., "tool_calls": ...}), then for each call a "tool"
    # TODO (task one_round): message with its "tool_call_id" and the result of tools.run(name, arguments) as "content";
    # TODO (task one_round): call llm.chat again with the same tools and return that reply's content.
    return llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}])["content"]


if __name__ == "__main__":
    print(answer_once("Are two stretchers free tomorrow?"))
