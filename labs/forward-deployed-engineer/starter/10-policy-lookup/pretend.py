"""Put a pretend part in place of a real one, and see what the rest of Claimdesk does with it. Two ways to run it:

python pretend.py model "Yes, glass is always covered [C12]."
    The model "answers" with your text. Nothing is sent and nothing is paid. You see what cited_answer makes of it.
python pretend.py search C12 C1 C7
    The search "finds" the clauses that you name ("all" for the whole wording). The real model answers.
"""
import sys
from types import SimpleNamespace as Box

import lookup


def pretend_model(text):
    """Something that cited_answer can use like the OpenAI client. Its model always answers with this text."""
    answer = Box(choices=[Box(message=Box(content=text))])
    return Box(chat=Box(completions=Box(create=lambda **request: answer)))


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("model", "search"):
        sys.exit(__doc__)
    part, given, clauses = sys.argv[1], sys.argv[2:], lookup.load_clauses()
    if part == "model":
        for text in given:
            print(lookup.cited_answer("Is a cracked windscreen paid without the deductible?", clauses, pretend_model(text)))
    else:
        ids = list(clauses) if given == ["all"] else given
        lookup.find_clauses = lambda question, clauses, k=3: ids  # in place of the search
        print(lookup.cited_answer("Do we pay for a puncture?", clauses))
