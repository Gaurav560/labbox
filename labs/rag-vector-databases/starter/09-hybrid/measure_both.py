"""Chapter 9: run with  python measure_both.py   Your best_of_both against the searches of this chapter, on the 26 test
questions. How often does the right chunk come first, and how often is it in the top 5?"""
from fieldbook import Index, load_corpus, load_questions

from best_of_both import best_of_both

index = Index(load_corpus())
questions = load_questions()
searches = {
    "dense (meaning)": lambda q: index.dense(q, k=5),
    "BM25 (words)": lambda q: index.keyword(q, k=5),
    "hybrid (RRF)": lambda q: [chunk["id"] for chunk in index.hybrid(q, k=5)],
    "best_of_both (yours)": lambda q: best_of_both(q, index)[:5],
}


def first(q, ids):
    return ids[:1] != [] and ids[0] in q["answers"]


def in_top_5(q, ids):
    return any(i in q["answers"] for i in ids)


print(f"{len(questions)} questions          first  top 5")
found = {}
for name, search in searches.items():
    found[name] = [search(q["question"]) for q in questions]
    print(f"{name:22} {sum(map(first, questions, found[name])):5} {sum(map(in_top_5, questions, found[name])):6}")

yours, dense = found["best_of_both (yours)"], found["dense (meaning)"]
lost = [f"{q['question']}  It is {' or '.join(q['answers'])}, and you found {', '.join(map(str, ids))}."
        for q, ids in zip(questions, yours) if not in_top_5(q, ids)]
later = [f"{q['question']}  You found {', '.join(map(str, ids[:3]))}, ..."
         for q, ids, before in zip(questions, yours, dense) if first(q, before) and not first(q, ids)]
print("\nNot in your top 5:", *(lost or ["none"]), sep="\n  ")
print("Dense search has it first, and you do not:", *(later or ["none"]), sep="\n  ")
