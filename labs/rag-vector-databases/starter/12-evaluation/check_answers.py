"""Chapter 12: run with  python check_answers.py  or  python check_answers.py all
Measures the answers: code checks the citations, and a model judges whether the sources support every statement."""
import json
import re
import sys
import textwrap

from openai import OpenAI

from fieldbook import NOT_FOUND, Index, answer, grounded_messages, load_corpus, load_questions, two_stage

JUDGE = ("You check an answer of a rangers' assistant against its numbered sources. Split the answer into its single "
         "statements. For each one, first copy the words of the source that it is about. Then compare: do these words say "
         "the same? A different number, date, animal or place means no, and so does a statement that no source makes. "
         "An honest remark about the sources counts as supported, for example that they do not cover something or that the "
         "rule depends on the animal. Reply with JSON: "
         '{"statements": [{"statement": "...", "source_says": "...", "supported": true or false}]}.')

index = Index(load_corpus())
client = OpenAI()


def citation_problem(text, source_ids, right_ids):
    """What is wrong with the citations of an answer, or None. Plain code, no model."""
    if text == NOT_FOUND:
        return "says not found, although the documents have the answer"
    cited = [int(number) for number in re.findall(r"\[(\d+)\]", text)]
    if not cited:
        return "cites nothing"
    if min(cited) < 1 or max(cited) > len(source_ids):
        return f"cites a source that does not exist: {cited}"
    if not {source_ids[number - 1] for number in cited} & set(right_ids):
        return "cites no right chunk"
    return None


def judge(question, text, sources):
    """The statements of an answer that its sources do not support, in the eyes of the model."""
    task = grounded_messages(question, sources)[1]["content"] + "\n\nAnswer: " + text
    reply = client.chat.completions.create(
        model="lab-chat", temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": JUDGE}, {"role": "user", "content": task}])
    return [s for s in json.loads(reply.choices[0].message.content)["statements"] if not s["supported"]]


def show(text, problem, doubts):
    """Prints an answer and what the two checks say about it."""
    lines = [("  ", text), ("    ", f"citations: {problem or 'good'}"), ("    ", f"judge: {'NOT supported' if doubts else 'supported'}")]
    for doubt in doubts:
        lines += [("      ", "answer: " + doubt["statement"]), ("      ", "source: " + str(doubt.get("source_says") or "nothing about it"))]
    for indent, line in lines:
        print(textwrap.fill(line, 110, initial_indent=indent, subsequent_indent=indent))


questions = load_questions()
check_all = sys.argv[1:] == ["all"]
if not check_all:
    bison = questions[9]
    sources = two_stage(bison["question"], index)
    print("First the checks themselves, on four answers that we wrote.\n" + bison["question"])
    for text in ("Stay at least 50 metres away. [1]", "Stay at least 20 metres away. [1]", "Stay at least 50 metres away.",
                 "Stay at least 50 metres away, and blow your whistle to warn it. [1]"):
        show(text, citation_problem(text, [s["id"] for s in sources], bison["answers"]), judge(bison["question"], text, sources))
    print("\nNow Fieldbook's own answers.")

chosen = questions if check_all else [questions[22], questions[18], questions[0]]
good_citations = supported = 0
for item in chosen:
    sources = two_stage(item["question"], index)
    result = answer(item["question"], sources, client)
    problem = citation_problem(result["answer"], result["sources"], item["answers"])
    doubts = judge(item["question"], result["answer"], sources)
    good_citations += not problem
    supported += not doubts
    if not check_all or problem or doubts:
        print(item["question"])
        show(result["answer"], problem, doubts)
print(f"\n{len(chosen)} answers: {good_citations} with good citations, {supported} supported by their sources")
