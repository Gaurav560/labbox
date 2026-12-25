"""The repair job again, as plain Python functions: @task steps are saved, @entrypoint makes it durable."""
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.func import entrypoint, task
from langgraph.types import interrupt

import board

APPROVAL_OVER = 50_000
saver = SqliteSaver(sqlite3.connect("jobs.db", check_same_thread=False))


# TODO (task task_steps): after a crash, a resume must not do again what was done. Make each of these three functions a step
#   whose result is saved. repair_job below still has to return its three lines of text.
def book_crew(job: str) -> str:
    return board.book_crew(job)


def order_parts(job: str) -> str:
    return board.order_parts(job)


def send_sms(job: str) -> str:
    return board.send_sms(job)


@entrypoint(checkpointer=saver)
def repair_job(order: dict) -> list[str]:
    job = order["job"]
    # TODO (task approval_in_flow): a job over APPROVAL_OVER waits here for the engineer. After a no, the function ends with
    #   one line that says so, and nothing is booked.
    log = [book_crew(job), order_parts(job)]
    log.append(send_sms(job))
    return log
