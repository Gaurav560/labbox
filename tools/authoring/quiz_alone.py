"""Which questions may be asked in a quiz battle? Players see them without their lesson, so each one was judged by somebody who had not read it.

  backend/.venv/bin/python tools/authoring/quiz_alone.py                 prints the questions that nobody has judged yet (JSON, one a line, no answers)
  backend/.venv/bin/python tools/authoring/quiz_alone.py answers.jsonl   takes over the judgements: {"key": "...", "choice": "B", "alone": true}

The judge solves each question from the question and its options alone. "alone" is false when that is impossible: it names things that only the
lesson showed, needs code or output that is not there, or asks for a decision made in the lesson. A "choice" that differs from the lesson's answer
is printed: then the question or its answer needs a second look. The result stands in labs/.quiz-not-alone.json (app/quiz.py reads it). A question
that is reworded gets a new key, so it is printed here again."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app import quiz  # noqa: E402
from app.labs import all_labs, init_labs  # noqa: E402


def main() -> None:
    init_labs(ROOT / "labs")
    now = {}  # key: (where, the question)
    for lab in all_labs():
        for ch in lab.chapters:
            for i, step in enumerate(lab.chapter_steps(ch.id)):
                if lab.listed and step.type == "predict" and quiz.usable(step, set()):
                    now[quiz.question_mark(step.predict)] = (f"{lab.id}:{ch.id}:{i}", step.predict)
    said = quiz.judged(ROOT / "labs")
    if len(sys.argv) > 1:
        for line in Path(sys.argv[1]).read_text().splitlines():
            a = json.loads(line)
            if a["key"] not in now:
                continue
            said["judged"].add(a["key"])
            (said["not_alone"].discard if a["alone"] else said["not_alone"].add)(a["key"])
            where, p = now[a["key"]]
            if a.get("choice") and a["choice"] != chr(65 + p.answer):
                print(f"look at {where}: the lesson says {chr(65 + p.answer)}, the judge {a['choice']}: {p.question[:120]!r}")
        keep = {k: sorted(v & now.keys()) for k, v in said.items()}
        about = "Quiz questions that need their lesson, and all that were judged: tools/authoring/quiz_alone.py"
        (ROOT / "labs" / quiz.NOT_ALONE_FILE).write_text(json.dumps({"about": about, **keep}, indent=0) + "\n")
        print(f"{len(keep['judged'])} of {len(now)} questions judged, {len(keep['not_alone'])} need their lesson")
        return
    for key, (where, p) in now.items():
        if key not in said["judged"]:
            print(json.dumps({"key": key, "course": where.split(":")[0], "question": p.question, "options": {chr(65 + i): o.text for i, o in enumerate(p.options)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
