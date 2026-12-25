import os
import uuid

import r

STEPS = ["book_crew", "order_parts", "send_sms"]
FUTURE = "A call is left without .result(): the list holds a future, and a checkpoint cannot save that."
BRACKETS = "A .result stands there without its brackets. Only .result() waits for the step and gives you its text."


def _lines(job):
    return [f"{job}: crew booked (South zone, tomorrow 8:00)", f"{job}: parts ordered, Rs 18,000 (200 mm valve, 2 couplings)", f"{job}: SMS sent to the citizen"]


def _fresh(fails=0):
    """An empty record, an SMS gateway that fails `fails` times, and the number of a job that never ran."""
    import board
    os.environ["SMS_FAILS"] = str(fails)
    board.ATTEMPTS["sms"] = 0
    board.RECORD.unlink(missing_ok=True)
    job = f"J-{uuid.uuid4().hex[:6]}"
    return job, {"configurable": {"thread_id": job}}


def _record():
    import board
    return board.RECORD.read_text().splitlines() if board.RECORD.exists() else []


def _count(lines):
    return ", ".join(f"{sum(what in line for line in lines)} {name}" for what, name in [("crew booked", "crew"), ("parts ordered", "parts order"), ("SMS sent", "SMS")])


def _unfinished(error):
    """The slip of the first task that a TypeError tells about, or nothing: a future or a method cannot be saved."""
    return FUTURE if "Future" in str(error) else BRACKETS if "serializable: method" in str(error) else None


def test_task_steps():
    def check():
        import board
        from flow import repair_job
        name = "task_steps"
        job, config = _fresh(fails=1)
        steps = []

        class Waits(Exception):
            """The job asks the engineer, which is the next task."""

        def run(value):
            for update in repair_job.stream(value, config, stream_mode="updates"):
                steps.extend(update)
                if "__interrupt__" in update:
                    raise Waits
                if "repair_job" in update:
                    return update["repair_job"]

        try:
            run({"job": job, "estimate": 18000})
        except board.SmsTimeout:
            pass
        except Waits:
            return r.failed(name, "A job of Rs 18,000 stopped with a question. Only a job over Rs 50,000 waits for the engineer.", "the three steps", "a question")
        except AttributeError as e:
            if "result" not in str(e):
                raise
            return r.failed(name, "One of the three functions is not a task yet: its call gives a text, and a text has no .result().", "three tasks", str(e))
        except TypeError as e:
            if not _unfinished(e):
                raise
            return r.failed(name, _unfinished(e), "three lines of text", str(e))
        try:
            result = run(None)
        except TypeError as e:
            if not _unfinished(e):
                raise
            return r.failed(name, _unfinished(e), "three lines of text", str(e))
        lines = _record()
        if _count(lines) == "1 crew, 1 parts order, 0 SMS":
            return r.failed(name, "The SMS gateway timed out, and then the job ended without an SMS. " + ("Your except catches the timeout, so nobody hears of it, and there is nothing left to resume. " if r.catches_all("flow.py") else "")
                            + "The error has to come out: then a resume carries on at the SMS.", "1 crew, 1 parts order, 1 SMS", _count(lines))
        if _count(lines) != "1 crew, 1 parts order, 1 SMS":
            return r.failed(name, "A job crashed at the SMS and was resumed, and the record of the board shows work that was done twice or not at all. The result of a step is saved only when its function is a task.",
                            "1 crew, 1 parts order, 1 SMS", _count(lines))
        if isinstance(result, list) and any(hasattr(x, "result") for x in result):
            return r.failed(name, FUTURE, "three lines of text", result)
        if isinstance(result, list) and any(callable(x) for x in result):
            return r.failed(name, BRACKETS, "three lines of text", result)
        if result != _lines(job):
            return r.failed(name, "Nothing was done twice, but repair_job should return the three lines of text, in the order crew, parts, SMS.", _lines(job), result)
        missing = [s for s in STEPS if s not in steps]
        if missing:
            return r.failed(name, f"The job works, but {' and '.join(missing)} did not run as a task, so its result is not saved as a step.", STEPS, [s for s in STEPS if s in steps])
        r.passed(name, "The finished steps came from the checkpoint, and only the SMS ran again.")
    r.task("task_steps", check)


def test_approval_in_flow():
    def check():
        from langgraph.types import Command
        from flow import repair_job
        name = "approval_in_flow"

        def ask(estimate):
            job, config = _fresh()
            result = repair_job.invoke({"job": job, "estimate": estimate}, config)
            asked = repair_job.get_state(config).interrupts
            return job, config, result, asked[0].value if asked else None

        try:
            for estimate in (1200, 50_000):
                job, _, result, question = ask(estimate)
                if question is not None:
                    return r.failed(name, f"A job of Rs {estimate:,} stopped for approval. Only a job over Rs 50,000 needs the engineer.", "no question", question)
                if result != _lines(job):
                    return r.failed(name, f"A job of Rs {estimate:,} should run its three steps, as before.", _lines(job), result)
            for estimate, answer in [(65_000, {"approve": True, "note": "go ahead"}), (54_000, {"approve": False, "note": "no budget"}), (50_001, {"approve": False}), (90_000, {"approve": True})]:
                job, config, result, question = ask(estimate)
                if question is None:
                    hidden = " interrupt stops the function by raising an exception, and an except that catches every error takes the pause for a mistake. Leave interrupt outside of the try." if r.catches_all("flow.py") else ""
                    return r.failed(name, f"A job of Rs {estimate:,} ran without the engineer. It has to stop and hand her a question.{hidden}", "a question", result)
                want = {"job": job, "estimate": estimate, "question": "Approve this repair?"}
                if not isinstance(question, dict) or any(question.get(k) != v for k, v in want.items()):
                    return r.failed(name, "The job stops, but the question is not complete. The engineer needs the job, the estimate and the question.", want, question)
                if _record():
                    return r.failed(name, "The job stops for the engineer, but something was booked before she answered. Ask before the first step.", "nothing booked", _count(_record()))
                try:
                    result = repair_job.invoke(Command(resume=answer), config)
                except KeyError as e:
                    if e.args[0] != "note":
                        raise
                    return r.failed(name, "The engineer said no and left the note out, and the job stopped with KeyError: 'note'. Then the brackets stay empty.", f"{job}: refused ()", "KeyError: 'note'")
                if answer["approve"]:
                    if result != _lines(job):
                        return r.failed(name, "The engineer said yes. The three steps should run, and repair_job should return their lines.", _lines(job), result)
                    continue
                if _record():
                    return r.failed(name, "The engineer said no, and the job was carried out all the same. A no has to end the function.", "nothing booked", _count(_record()))
                want = [f"{job}: refused ({answer.get('note', '')})"]
                if result != want:
                    note = "her note in the brackets" if answer.get("note") else "empty brackets, because she left no note"
                    return r.failed(name, f"Nothing was booked after the no, which is right. But repair_job should return a list with one line: the job, the word refused, and {note}.", want, result)
            other = r.with_constant("flow.py", "APPROVAL_OVER", 20_000)
            if other:
                job, config = _fresh()
                other.repair_job.invoke({"job": job, "estimate": 30_000}, config)
                if not other.repair_job.get_state(config).interrupts:
                    return r.failed(name, "Check set APPROVAL_OVER to 20,000, and a job for Rs 30,000 still ran without the engineer. Compare the estimate with APPROVAL_OVER, not with a number of your own.", "a question", "no question")
        except TypeError as e:
            if not _unfinished(e):
                raise
            return r.failed(name, _unfinished(e) + " That belongs to the first task of this chapter: finish it first.", "three lines of text", str(e))
        r.passed(name, "The job waited for the engineer. A yes carried it out, and a no ended it with nothing booked.")
    r.task("approval_in_flow", check)
