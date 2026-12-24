"""Chapter 12: run with  python rewrite.py  or  python rewrite.py short  (or expand, or answer)
A model rewrites the 26 test questions before the search. Does the search get better?"""
import json
import sys

from openai import OpenAI

from fieldbook import Index, hit_rate, load_corpus, load_questions, mrr, rerank

index = Index(load_corpus())
by_id = {chunk["id"]: chunk for chunk in index.chunks}
titles = "; ".join(chunk["title"] for chunk in index.chunks if chunk["kind"] == "manual")

START = "Rangers of a wildlife sanctuary ask these questions in everyday words. "
WAYS = {
    "manual": "Rewrite each one as a full question in the words of the field manual. Its sections are: " + titles + ". ",
    "short": "Rewrite each one as a short search query of a few words. ",
    "expand": "Repeat each question, and put three to six more words after it that the field manual may use for the same things. ",
    "answer": "For each one, write a short sentence that could stand in the field manual and answer it. Invent the details. ",
}
END = ('Keep every code, name and date exactly as it is. '
       'Reply with JSON: {"queries": [one text for each question, in the same order, without its number]}.')


def rewrite(questions, way):
    """The questions in other words: one call to the model for all of them."""
    numbered = "\n".join(f"{n}. {question}" for n, question in enumerate(questions, start=1))
    reply = OpenAI().chat.completions.create(
        model="lab-chat", temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": START + WAYS[way] + END}, {"role": "user", "content": numbered}])
    return json.loads(reply.choices[0].message.content)["queries"]


def place(ids, right_ids):
    """Where the first right chunk stands: 1 is the best, 21 means that it is not among the first 20."""
    return next((n for n, chunk_id in enumerate(ids, start=1) if chunk_id in right_ids), 21)


def show(name, results):
    print(f"{name:32}{hit_rate(results, right, 1):7.0%}{hit_rate(results, right, 5):7.0%}{mrr([ids[:5] for ids in results], right):7.2f}")


asked = [item["question"] for item in load_questions()]
right = [item["answers"] for item in load_questions()]
new = rewrite(asked, sys.argv[1] if sys.argv[1:] else "manual")
if len(new) != len(asked):
    sys.exit(f"The model gave {len(new)} texts back for {len(asked)} questions. Run it again.")
before = [[chunk["id"] for chunk in index.hybrid(question, k=20)] for question in asked]
after = [[chunk["id"] for chunk in index.hybrid(question, k=20)] for question in new]

print(f"{'pipeline':32}{'hit@1':>7}{'hit@5':>7}{'MRR':>7}")
show("hybrid, as asked", before)
show("hybrid, rewritten", after)
for name, found in (("hybrid + rerank, as asked", before), ("hybrid + rerank, rewritten", after)):
    show(name, [[chunk["id"] for chunk in rerank(question, [by_id[i] for i in ids])] for question, ids in zip(asked, found)])

print("\nQuestions whose right chunk was, or is now, outside the first five:")
for question, other, old, now, good in zip(asked, new, before, after, right):
    if max(place(old, good), place(now, good)) > 5:
        print(f"  {question}\n    -> {other}\n    the right chunk was in place {place(old, good)}, and is now in place {place(now, good)}")
