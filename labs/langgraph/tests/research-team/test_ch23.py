import r

QUESTIONS = ["What changed in April?", "Where are the leaks?", "What did the council decide?"]
KNOWN = {"pressure-log", "field-notes", "council-minutes"}
OLD_PIPE = "The pipe under Station Road is old, and its joints were last resealed almost thirty years ago."


def test_fan_out_questions():
    def check():
        from langgraph.types import Send
        from team import fan_out
        name = "fan_out_questions"
        for questions in (QUESTIONS, QUESTIONS[:1], [*QUESTIONS, "How old is the pipe?", "Where is the valve?"]):
            got = fan_out(r.state(fan_out, topic="Why more leaks?", questions=list(questions)))
            many = f"{len(questions)} runs of research" if len(questions) > 1 else "1 run of research"
            if isinstance(got, Send):
                got = [got]
            if not isinstance(got, (list, tuple)):
                return r.failed(name, "fan_out should return a list of Send objects.", many, repr(got)[:200])
            if not got:
                return r.failed(name, "fan_out returns an empty list, so no question reaches a researcher.", many, "[]")
            if not all(isinstance(s, Send) for s in got):
                return r.failed(name, "The list should hold Send objects. The name of a node alone starts research once, with the whole state of the study, and there is no single question in it.",
                                many, repr(got)[:200])
            if any(s.node != "research" for s in got):
                return r.failed(name, "Each Send names the node that it starts. Here that is research.", "research", ", ".join(sorted({str(s.node) for s in got})))
            if any(not isinstance(s.arg, dict) or "question" not in s.arg for s in got):
                return r.failed(name, "research reads its question from a dict, under the key question. This Send carries something else.", '{"question": ...}', repr(got[0].arg)[:200])
            if len(got) != len(questions):
                return r.failed(name, "Every question needs a run of its own, however many the plan has.", many, f"{len(got)} Send" + ("" if len(got) == 1 else "s"))
            if sorted(map(str, (s.arg["question"] for s in got))) != sorted(questions):  # in any order: they all run at the same time
                return r.failed(name, "Each run should get one of the questions, as a text.", questions, [s.arg["question"] for s in got])
            if any(set(s.arg) != {"question"} for s in got):
                return r.failed(name, "Each researcher should get its question and nothing else.", '{"question": ...}', "the keys " + ", ".join(sorted(got[0].arg)))
        r.passed(name, "Three questions, three researchers, all at the same time.")
    r.task("fan_out_questions", check)


def test_check_citations():
    def check():
        from team import check_citations
        name = "check_citations"
        for paragraph, want, why in [
            ("Pressure was raised in April [pressure-log].", [], "This paragraph names a real record, so there is nothing to report."),
            ("Most leaks are near the towers [field-notes, pressure-log].", [], "This paragraph names two real records, so there is nothing to report."),
            (OLD_PIPE, [f"no source: {OLD_PIPE[:60]}"], "This paragraph names no source at all."),
            ("The council said yes [council-notes].", ["unknown source [council-notes]"], "The board has no record called council-notes."),
            ("The valve is ordered [pressure-log, budget-2025, council-notes].", ["unknown source [budget-2025]", "unknown source [council-notes]"],
             "One of these three names is a real record, two are not. Each of the two is a problem of its own."),
        ]:
            got = check_citations(paragraph, set(KNOWN))
            if got is None:
                return r.failed(name, "check_citations gives nothing back. The last line should return the list problems.", want, "None")
            if any(not isinstance(problem, str) for problem in got):
                return r.failed(name, "problems should hold texts, one for each problem. Here a whole list is inside the list: += adds the entries of a list one by one, append adds the list itself.",
                                want or "no problems", got)
            if sorted(got) != sorted(want):
                if len(got) == len(want):
                    why = "The problem is found, but its text is not the one in the lesson's table. Of a long paragraph, it shows the first 60 characters."
                return r.failed(name, f'{why} The paragraph was: "{paragraph}"', want or "no problems", list(got) or "no problems")
        report = f"**Leaks on Station Road**\n\nPressure was raised in April [pressure-log].\n\n{OLD_PIPE}\n\nThe council said yes [council-notes]."
        want = [f"no source: {OLD_PIPE[:60]}", "unknown source [council-notes]"]
        got = check_citations(report, set(KNOWN))
        if any(str(problem).startswith("no source: **Leaks") for problem in got or []):
            return r.failed(name, "A problem shows the start of the whole report. It should show the start of the paragraph that has no source.", want, got)
        if sorted(map(str, got)) != sorted(want):
            why = " Look how far your lines are indented: they belong inside the loop, like the line with cited, and return problems comes after it." if len(got) < len(want) else ""
            return r.failed(name, f"Alone, every paragraph is judged well, but in a whole report with a title and three paragraphs something is lost or added.{why}", want, got)
        for paragraph, want in [("The tank is full [tank-log].", []), ("Pressure was raised in April [pressure-log].", ["unknown source [pressure-log]"])]:
            got = check_citations(paragraph, {"tank-log"})
            if list(got) != want:
                return r.failed(name, "Check called your function with other records: known held only tank-log. Look the names up in known, not in the folder sources and not in a list of your own.", want or "no problems", list(got) or "no problems")
        r.passed(name, "A paragraph without a source and an invented record were both caught, in Python.")
    r.task("check_citations", check)
