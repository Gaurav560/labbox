"""Chapter 26: Navin answers the golden set, and gets its marks. Run with  python main.py"""
from pathlib import Path

from evals import GOLDEN, judge, pass_rate
from rag import rag_agent

agent = rag_agent()
answers = []
for entry in GOLDEN:
    question, phrase, rule_file = entry
    answer = agent.invoke({"messages": [{"role": "user", "content": question}]})["messages"][-1].content
    answers.append(answer)
    print(f"> {question}\n  {answer}")
    print(f"  phrase {phrase!r}: {'found' if pass_rate([answer], [entry]) else 'MISSING'}")
    if rule_file:
        grade = judge(question, answer, Path("rules", rule_file).read_text())
        print(f"  judge: {'no grade yet' if grade is None else ('correct: ' if grade.correct else 'WRONG: ') + grade.reason}")
    print()
print(f"golden set: {pass_rate(answers, GOLDEN):.0%} of the answers contain their phrase")
