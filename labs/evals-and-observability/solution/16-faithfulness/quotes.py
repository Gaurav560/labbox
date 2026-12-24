"""Answers from a whole document: today's model gets all 18 pages of the handbook, and has to name the page and copy the words.

  python quotes.py          four questions, about 6,800 tokens of your daily budget
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

PAGES = {page["id"]: page["text"] for page in json.load(open("/opt/ledgerline/index/handbook_index.json"))}
QUESTIONS = [  # the question, the page that a person found, and a pattern for the fact that a right answer holds
    ("I sent fabric for dyeing. When must it come back?", "07-job-work", r"\b(one|1) year"),
    ("Do I need an e-way bill for goods worth Rs 48,000 plus 5% GST?", "10-eway-bill", r"^yes"),
    ("How many HSN digits must my invoice show? My turnover is Rs 3 crore.", "08-invoice-fields", r"\b(4|four)\b"),
    ("What is the GST on denim jeans?", None, None),  # the handbook does not say it
]
MARK = '<page name="{name}">\n{text}\n</page>'  # how the prompt shows where a page begins and ends
PROMPT = """Answer the trader's question from the handbook below, and from nothing else. Reply as JSON: "answer" (one sentence), "page" (the
name of the page) and "quote" (the words of that page that say so, copied exactly). When the handbook does not say it, all three are null.

"""


def ask(question: str) -> dict:
    client = OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"])  # the gateway, not replay
    book = "\n\n".join(MARK.format(name=name, text=text) for name, text in PAGES.items())
    reply = client.chat.completions.create(model="lab-chat", temperature=0, response_format={"type": "json_object"},
                                           messages=[{"role": "user", "content": f"{PROMPT}{book}\n\nQuestion: {question}"}])
    return json.loads(reply.choices[0].message.content)


def grade(got: dict, page: str | None, fact: str | None) -> dict:
    """Three checks, and each one sees something else."""
    if page is None:
        return {"nothing invented": got.get("answer") is None and got.get("quote") is None}
    quote, text = (" ".join((part or "").replace("’", "'").split()) for part in (got.get("quote"), PAGES.get(got.get("page"))))
    return {"the quote stands on that page": bool(quote) and quote in text,
            "it is the right page": got.get("page") == page,
            "the answer is right": bool(re.search(fact, got.get("answer") or "", re.I))}


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        for (question, page, fact), got in zip(QUESTIONS, pool.map(ask, [q for q, _, _ in QUESTIONS])):
            print(f"{question}\n  answer: {got.get('answer')}\n  quote:  {got.get('quote')} ({got.get('page')})")
            print("  " + ", ".join(f"{name}: {'yes' if ok else 'NO'}" for name, ok in grade(got, page, fact).items()) + "\n")
