import os
import time as real_time
from types import SimpleNamespace

import r


class NoPhoneNumber(Exception):
    """An error that no retry can repair: this citizen left no phone number."""


class SupplierDown(Exception):
    """An error in the middle of a job, at a step without a retry policy."""


def _gateway(monkeypatch, fails, error=None):
    """The board's systems, new: no record yet, and an SMS gateway that fails its first attempts. Returns board and the waits."""
    import board
    from langgraph.pregel import _retry
    waits = []
    pretend = SimpleNamespace(**{name: getattr(real_time, name) for name in dir(real_time) if not name.startswith("_")})
    pretend.sleep = waits.append  # note the wait, do not wait
    monkeypatch.setattr(_retry, "time", pretend)
    os.environ["SMS_FAILS"] = str(fails)
    board.ATTEMPTS["sms"] = 0
    board.RECORD.unlink(missing_ok=True)
    if error:
        def send_sms(job):
            board.ATTEMPTS["sms"] += 1
            raise error
        monkeypatch.setattr(board, "send_sms", send_sms)
    return board, waits


def _run(job):
    from langgraph.checkpoint.memory import InMemorySaver
    from job import build_graph
    app = build_graph(InMemorySaver())  # an error in here is not the job's: r.task names the line
    try:
        return app.invoke({"job": job}, {"configurable": {"thread_id": job}}), None
    except Exception as e:  # noqa: BLE001
        return None, e


def test_retry_sms(monkeypatch):
    def check():
        board, waits = _gateway(monkeypatch, 2)
        state, error = _run("J-1")
        tries = board.ATTEMPTS["sms"]
        if error is not None:
            if not isinstance(error, board.SmsTimeout):
                return r.failed("retry_sms", "The SMS gateway timed out, and then the job stopped with a different error. "
                                f"Look at the settings of the retry policy again. {type(error).__name__}: {error}")
            why = ("The node notify_citizen has no retry policy yet, or its policy does not retry after an SmsTimeout." if tries == 1
                   else "The policy allows too few attempts.")
            return r.failed("retry_sms", f"The SMS gateway timed out twice, and the job stopped. {why}",
                            "3 attempts, the third one works", f"{tries} attempt(s), then SmsTimeout")
        if tries != 3 or "J-1: SMS sent to the citizen" not in state["log"]:
            return r.failed("retry_sms", "After two timeouts, the third attempt should send the SMS.", "3 attempts and an SMS", f"{tries} attempt(s), log {state['log']}")
        if len(waits) == 2 and not 0.5 <= waits[0] <= 1.5:
            return r.failed("retry_sms", "The wait before the first retry should be half a second (LangGraph adds a random part of up to 1 second).",
                            "0.5 to 1.5 seconds", f"{waits[0]:.1f} seconds")

        board, waits = _gateway(monkeypatch, 99)
        _, error = _run("J-2")
        if board.ATTEMPTS["sms"] != 3:
            return r.failed("retry_sms", "The gateway stayed down the whole time. The job should stop after three attempts in all, the first one included.",
                            "3 attempts", f"{board.ATTEMPTS['sms']} attempts")

        board, waits = _gateway(monkeypatch, 0, NoPhoneNumber("no phone number for this citizen"))
        _run("J-3")
        if board.ATTEMPTS["sms"] != 1:
            return r.failed("retry_sms", "The SMS failed because the citizen has no phone number, and it was tried again. Only an SmsTimeout is worth a retry.",
                            "1 attempt", f"{board.ATTEMPTS['sms']} attempts")
        r.passed("retry_sms", "Two timeouts, then the SMS went. A gateway that stays down stops the job after 3 attempts, and any other error at once.")
    r.task("retry_sms", check)


def test_resume_job(monkeypatch):
    def check():
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.errors import EmptyInputError
        from job import build_graph, run_job
        board, _ = _gateway(monkeypatch, 99)
        app = build_graph(InMemorySaver())
        try:
            run_job(app, "J-2")
        except board.SmsTimeout:
            pass
        except EmptyInputError:
            return r.failed("resume_job", "A new job did not start: LangGraph got no input. None means \"carry on\", and a new job has nothing to carry on with. "
                            "Only a job that stopped part-way gets None.", 'a new job starts with {"job": ...}', "EmptyInputError")
        if not board.RECORD.exists():
            return r.failed("resume_job", "run_job was called for a new job, and no crew was booked. A new job still has to start from the beginning.",
                            "crew booked, parts ordered, then the SMS fails", "nothing happened")
        board.ATTEMPTS["sms"] = 0
        os.environ["SMS_FAILS"] = "0"
        state = run_job(app, "J-2")
        done = board.RECORD.read_text().splitlines()
        orders = sum("parts ordered" in line for line in done)
        if orders != 1:
            return r.failed("resume_job", "The job crashed at the SMS and was run again, and it started over: the parts were ordered a second time. "
                            "The state of the thread tells you whether a job stopped part-way.", "1 parts order", f"{orders} parts orders")
        if "J-2: SMS sent to the citizen" not in done:
            return r.failed("resume_job", "The parts were ordered once, but the second run did not send the SMS. It should carry on at the step that failed.",
                            "SMS sent to the citizen", done[-1])
        if not isinstance(state, dict) or "log" not in state:
            return r.failed("resume_job", "The job was carried on, but run_job did not return the state: main.py prints its log. Return what invoke gives back.",
                            "the state, with its log", repr(state))

        board, _ = _gateway(monkeypatch, 0)  # another job, which stops at another step
        order = board.order_parts

        def supplier_down(job):
            raise SupplierDown("the supplier's server is down")
        monkeypatch.setattr(board, "order_parts", supplier_down)
        app = build_graph(InMemorySaver())
        try:
            run_job(app, "J-3")
        except SupplierDown:
            pass
        monkeypatch.setattr(board, "order_parts", order)
        run_job(app, "J-3")
        done = board.RECORD.read_text().splitlines() if board.RECORD.exists() else []
        crews = sum("crew booked" in line for line in done)
        if crews != 1:
            return r.failed("resume_job", "A job that crashed at order_parts was run again, and it started over: the crew was booked a second time. A job can stop at "
                            "any step, so do not ask for one step by its name. Ask only whether the saved run has a next step.", "1 crew", f"{crews} crews")
        if "J-3: SMS sent to the citizen" not in done:
            return r.failed("resume_job", "A job that crashed at order_parts was run again, and it did not go on to the end.", "parts ordered, then the SMS", done[-1])
        r.passed("resume_job", "One job crashed at the SMS, another one at the parts. Each carried on where it had stopped: one crew, one parts order.")
    r.task("resume_job", check)
