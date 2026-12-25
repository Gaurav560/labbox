import os
import time as real_time
from types import SimpleNamespace

import r

ALL_STEPS = ["crew booked", "parts ordered", "SMS sent"]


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
    monkeypatch.setattr(_retry, "random", SimpleNamespace(uniform=lambda low, high: 0.0))  # no random part: the planned wait
    os.environ["SMS_FAILS"] = str(fails)
    board.ATTEMPTS["sms"] = 0
    board.RECORD.unlink(missing_ok=True)
    if error:
        def send_sms(job):
            board.ATTEMPTS["sms"] += 1
            raise error
        monkeypatch.setattr(board, "send_sms", send_sms)
    return board, waits


def _settings() -> tuple[bool, str]:
    """Has notify_citizen a retry policy, and what is wrong with the way it is written, before any run?"""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import RetryPolicy
    from job import build_graph
    policy = getattr(build_graph(InMemorySaver()).nodes.get("notify_citizen"), "retry_policy", None)
    if policy is RetryPolicy:
        return True, "retry_policy got the class RetryPolicy alone. Give it its three settings, in brackets behind its name."
    for one in policy if isinstance(policy, (list, tuple)) else []:
        if isinstance(getattr(one, "retry_on", None), (str, BaseException)):
            return True, "retry_on takes the class SmsTimeout itself: its name, without quotes and without brackets behind it."
    return bool(policy), ""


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
        has_policy, problem = _settings()
        if problem:
            return r.failed("retry_sms", problem)
        board, waits = _gateway(monkeypatch, 2)
        state, error = _run("J-1")
        tries = board.ATTEMPTS["sms"]
        if error is not None:
            if not isinstance(error, board.SmsTimeout):
                return r.failed("retry_sms", "The SMS gateway timed out, and then the job stopped with a different error. "
                                f"Look at the settings of the retry policy again. {type(error).__name__}: {error}")
            why = ("The node notify_citizen has no retry policy yet." if not has_policy
                   else "Its policy does not retry after an SmsTimeout." if tries == 1 else "The policy allows too few attempts.")
            return r.failed("retry_sms", f"The SMS gateway timed out twice, and the job stopped. {why}",
                            "3 attempts, the third one works", f"{tries} attempt(s), then SmsTimeout")
        if tries != 3 or "J-1: SMS sent to the citizen" not in state["log"]:
            return r.failed("retry_sms", "After two timeouts, the third attempt should send the SMS.", "3 attempts and an SMS", f"{tries} attempt(s), log {state['log']}")
        if not has_policy:
            return r.failed("retry_sms", "The SMS is tried again, but by a loop of your own. The task asks for LangGraph's own way: give the node a retry policy. "
                            "Then the function notify_citizen can stay as short as it was.", "a retry policy on the node notify_citizen", "no policy")
        if waits and abs(waits[0] - 0.5) > 0.01:
            return r.failed("retry_sms", "The planned wait before the first retry should be half a second. The setting for it counts in seconds. (LangGraph adds a random part of up to one second to it.)",
                            "0.5 seconds", f"{waits[0]:.1f} seconds")

        board, waits = _gateway(monkeypatch, 99)
        _, error = _run("J-2")
        if board.ATTEMPTS["sms"] != 3:
            return r.failed("retry_sms", "The gateway stayed down the whole time. The job should stop after three attempts in all, the first one included.",
                            "3 attempts", f"{board.ATTEMPTS['sms']} attempts")
        if error is None:
            return r.failed("retry_sms", "The gateway stayed down, and after the third attempt the job ended as if all was well. No citizen got an SMS. The error has to come out, "
                            "so that the job stops at this step and can carry on there later.", "SmsTimeout after 3 attempts", "no error")

        board, waits = _gateway(monkeypatch, 0, NoPhoneNumber("no phone number for this citizen"))
        _, error = _run("J-3")
        if board.ATTEMPTS["sms"] != 1:
            return r.failed("retry_sms", "The SMS failed because the citizen has no phone number, and it was tried again. Only an SmsTimeout is worth a retry.",
                            "1 attempt", f"{board.ATTEMPTS['sms']} attempts")
        if error is None:
            return r.failed("retry_sms", "The SMS failed because the citizen has no phone number, and the job ended as if all was well. That error has to come out at once.",
                            "NoPhoneNumber after 1 attempt", "no error")
        r.passed("retry_sms", "Two timeouts, then the SMS went. A gateway that stays down stops the job after 3 attempts, and any other error at once.")
    r.task("retry_sms", check)


def _new_app():
    """The learner's graph on an empty checkpointer. The retry policy has a check of its own: here every error stops the job at once."""
    from langgraph.checkpoint.memory import InMemorySaver
    from job import build_graph
    app = build_graph(InMemorySaver())
    for node in app.nodes.values():
        node.retry_policy = None
    return app


def _done(board) -> list[str]:
    """What the board's systems really did, in order: "crew booked", "parts ordered", "SMS sent"."""
    lines = board.RECORD.read_text().splitlines() if board.RECORD.exists() else []
    return [next((step for step in ALL_STEPS if step in line), line) for line in lines]


def test_resume_job(monkeypatch):
    def check():
        from langgraph.errors import EmptyInputError
        from job import run_job
        want = ", ".join(ALL_STEPS)

        board, _ = _gateway(monkeypatch, 99)  # the gateway is down, and the job stops at its last step
        app = _new_app()
        try:
            run_job(app, "J-2")
        except board.SmsTimeout:
            pass
        except EmptyInputError:
            return r.failed("resume_job", "A new job did not start: LangGraph got no input. None means \"carry on\", and a new job has nothing to carry on with. "
                            "Only a job that stopped part-way gets None.", 'a new job starts with {"job": ...}', "EmptyInputError")
        if not _done(board):
            return r.failed("resume_job", "run_job was called for a new job, and no crew was booked. A new job still has to start from the beginning.",
                            "crew booked, parts ordered, then the SMS fails", "nothing happened")
        os.environ["SMS_FAILS"] = "0"
        state = run_job(app, "J-2")
        done = _done(board)
        if done.count("parts ordered") != 1:
            return r.failed("resume_job", "The job crashed at the SMS and was run again, and it started over: the parts were ordered a second time. "
                            "The state of the thread tells you whether a job stopped part-way. Such a job gets None. Any dictionary, even an empty one, is a new input and starts from the beginning.",
                            "1 parts order", f"{done.count('parts ordered')} parts orders")
        if "SMS sent" not in done:
            return r.failed("resume_job", "The parts were ordered once, but the second run did not send the SMS. It should carry on at the step that failed.", want, ", ".join(done))
        if not isinstance(state, dict) or "log" not in state:
            return r.failed("resume_job", "The job was carried on, but run_job did not return the state: main.py prints its log. Return what invoke gives back.",
                            "the state, with its log", repr(state))

        board, _ = _gateway(monkeypatch, 0)  # another job, which stops at another step
        order = board.order_parts

        def supplier_down(job):
            raise SupplierDown("the supplier's server is down")
        monkeypatch.setattr(board, "order_parts", supplier_down)
        app = _new_app()
        try:
            run_job(app, "J-3")
        except SupplierDown:
            pass
        monkeypatch.setattr(board, "order_parts", order)
        run_job(app, "J-3")
        done = _done(board)
        if done.count("crew booked") != 1:
            return r.failed("resume_job", "A job that crashed at order_parts was run again, and it started over: the crew was booked a second time. A job can stop at "
                            "any step, so do not ask for one step by its name. Ask only whether the saved run has a next step.", "1 crew", f"{done.count('crew booked')} crews")
        if done != ALL_STEPS:
            return r.failed("resume_job", "A job that crashed at order_parts was run again, and it did not go through the rest of its steps. Let the graph carry on: it knows which steps are left.",
                            want, ", ".join(done))

        board, _ = _gateway(monkeypatch, 99)  # a third job: the gateway is still down when it is run again
        app = _new_app()
        for _ in range(2):
            try:
                run_job(app, "J-4")
            except board.SmsTimeout:
                pass
        os.environ["SMS_FAILS"] = "0"
        run_job(app, "J-4")
        done = _done(board)
        if done != ALL_STEPS:
            return r.failed("resume_job", "The gateway was still down when a stopped job was run again, and then the job started over. An except that catches every error takes that timeout for "
                            "\"there is nothing to carry on with\". Look at the saved state before you call invoke, or catch only the one error that you mean.", want, ", ".join(done))
        r.passed("resume_job", "One job crashed at the SMS, another one at the parts, a third one twice. Each carried on where it had stopped: one crew, one parts order.")
    r.task("resume_job", check)
