"""A conversation is a list you keep. The model remembers nothing between calls: every call sends the whole
conversation so far, and the model answers the last message.

  python converse.py
"""
import llm

SYSTEM = "You are Gearlog, the equipment desk of the Beas Valley Rescue Team in Manali. Answer in one or two sentences."
QUESTIONS = ["How many rescuers does it take to carry a loaded stretcher across a steep snow slope?",
             "And on flat ground?"]


def forgetful(questions: list[str]) -> list[str]:
    """Each question sent on its own: the model never sees the earlier ones."""
    return [llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": q}])["content"] for q in questions]


def converse(questions: list[str]) -> list[str]:
    messages = [{"role": "system", "content": SYSTEM}]
    replies = []
    for q in questions:
        messages.append({"role": "user", "content": q})
        reply = llm.chat(messages)
        messages.append({"role": "assistant", "content": reply["content"]})
        replies.append(reply["content"])
    return replies


if __name__ == "__main__":
    print("== forgetful")
    for q, a in zip(QUESTIONS, forgetful(QUESTIONS)):
        print(">", q, "\n ", a)
    print("== converse")
    for q, a in zip(QUESTIONS, converse(QUESTIONS)):
        print(">", q, "\n ", a)
