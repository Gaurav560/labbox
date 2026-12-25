"""The learner's tests are run on the correct desk (they must pass) and on desks with one bug planted (they must fail)."""
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile

import r

HERE = os.path.dirname(os.path.abspath(__file__))
REFERENCE = open(os.path.join(HERE, "desk_reference.py")).read()
TEAMS = '"dirty_water": "health team"'
# What the desk found, when it does not take the complaint for dirty water: another kind, and so another team.
OTHER = re.compile(r"assert '(repair crew|billing office|no_water|leak|billing|other)' ==")
# task: (the test function, [(what is wrong with the desk, the right code, the broken code, what the test should look at)])
TASKS = {
    "test_routes": ("test_dirty_water_goes_to_health", [
        ("dirty water goes to the repair crew", TEAMS + ", ", "", "Assert which team gets the complaint."),
        ("dirty water goes to the billing office", TEAMS, '"dirty_water": "billing office"', "Assert that the team is the health team, not only that it is another one."),
    ]),
    "test_interrupts": ("test_big_repair_waits_for_engineer", [
        ("a repair of Rs 65,000 goes ahead without the engineer", "APPROVAL_OVER = 50_000", "APPROVAL_OVER = 500_000", "Assert that the run stopped with a question."),
        ("the question does not show the estimate", '{"estimate": state["estimate"], "question"', '{"question"', "Assert the estimate inside the question."),
        ("her reason is lost, and the status is only 'refused: '", "refused: {decision.get('note', '')}", "refused: ", "Assert the whole status, with the note."),
        ("the citizen gets a reply although the engineer said no", 'return "reply" if state["status"] == "approved" else END', 'return "reply"', "Assert that the state has no reply after her no."),
    ]),
}


def _start(source: str, name: str) -> subprocess.Popen:
    work = tempfile.mkdtemp()
    for file in ("rules.py", "test_desk.py"):
        shutil.copy(file, work)
    with open(os.path.join(work, "desk.py"), "w") as f:
        f.write(source)
    env = {k: v for k, v in os.environ.items() if not k.startswith("OPENAI_")}  # a test must not need the real model
    return subprocess.Popen([sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", f"test_desk.py::{name}"],
                            cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _why(log: str) -> str:
    """The learner's line where the test stopped, and the error's own text."""
    lines = log.splitlines()
    here = [i for i, line in enumerate(lines) if re.match(r"test_desk\.py:\d+: in ", line)]
    error = next((line[1:].strip() for line in lines if re.match(r"E   \S", line)), "")
    if not here:
        return error or (lines[-1] if lines else "no output")
    number = lines[here[-1]].split(":")[1]
    code = lines[here[-1] + 1].strip() if here[-1] + 1 < len(lines) else ""
    return f"line {number}: `{code}`. {error}"


def _slip(task: str, name: str) -> str:
    """A slip in the learner's test that explains why it cannot fail, or ""."""
    tree = next(n for n in ast.walk(ast.parse(open("test_desk.py").read())) if isinstance(n, ast.FunctionDef) and n.name == name)
    parts = list(ast.walk(tree))
    if any(isinstance(n, ast.Assert) and n.msg is not None and isinstance(n.test, (ast.Subscript, ast.Name, ast.Attribute, ast.Constant)) for n in parts):
        return "A comma in an assert does not compare: what stands behind it is only the text to show when the assert fails. Compare the two with ==."
    if any(isinstance(n, ast.Try) for n in parts):
        return "An except in your test catches the failed assert too, so the test can never fail. Take the try away."
    if task == "test_routes" and any(isinstance(n, ast.Name) and n.id == "TEAMS" for n in parts):
        return "Your test reads the right name out of the desk itself, so it takes over the desk's mistake. Write the name that must be right into the test."
    if task == "test_interrupts" and re.search(r"[\"']approve[\"']\s*[:=]\s*True", ast.unparse(tree)):
        return "In your test the engineer says yes. Refuse the repair, as the task asks: then her no is tested."
    return ""


def check_task(task: str):
    name, bugs = TASKS[task]

    def check():
        import test_desk  # a line at the bottom of the file that fails is reported here, with its own text
        if not callable(getattr(test_desk, name, None)):
            return r.failed(task, f"The function {name} is missing in test_desk.py. Keep its name: pytest and this check look for it.")
        assert all(REFERENCE.count(good) == 1 for _, good, _, _ in bugs)
        runs = [_start(REFERENCE, name)] + [_start(REFERENCE.replace(good, bad), name) for _, good, bad, _ in bugs]
        logs = [p.communicate(timeout=150)[0] for p in runs]
        if runs[0].returncode:
            why = _why(logs[0])
            if "credentials" in why or "api_key" in why:
                return r.failed(task, "Your test builds the desk with the real model. That is slow and costs money, and the answer changes. Hand fake_llm() to build_graph.", "a test without a real model", why)
            look = " Look at what this line expects." if "AssertionError" in why else ""
            if task == "test_routes" and OTHER.search(why):
                look = " The desk does not take your complaint for dirty water. Look into rules.py: which words count?"
            return r.failed(task, f"{name} fails on the correct desk, in {why}.{look}", "passes on the correct desk", "failed")
        for (bug, _, _, hint), p in zip(bugs, runs[1:]):
            if p.returncode == 0:
                return r.failed(task, f"On the correct desk your test passes, which is right. But it also passes on a desk where {bug}. {_slip(task, name) or hint}", "the test fails on the broken desk", "it passed")
        r.passed(task, f"Your test passes on the correct desk, and it noticed {'both' if len(bugs) == 2 else f'all {len(bugs)}'} planted bugs.")
    r.task(task, check)


def test_routes():
    check_task("test_routes")


def test_interrupts():
    check_task("test_interrupts")
