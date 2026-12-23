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
    # TODO (task one_round): this never tells the model about its tool, so it can only say that it does not know. Offer
    # TODO (task one_round): it the tools. If it answers in words, that is the answer. If it asks for tools, run every
    # TODO (task one_round): call, add the model's request and your results to the conversation, and ask once more: the
    # TODO (task one_round): second reply is the answer.
    return llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}])["content"]


if __name__ == "__main__":
    print(answer_once("How many stretchers are free tomorrow?"))
