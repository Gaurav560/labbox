"""More tools: one with a calculation the co-op must get right, one that knows who is asking."""
from dataclasses import dataclass

from langchain.tools import ToolRuntime, tool

# The co-op's records: member id -> (name, acres farmed, crates in cold storage)
MEMBERS = {"M-104": ("Ravi Patil", 3.0, 40), "M-221": ("Asha Shinde", 1.5, 0)}


@dataclass
class Member:
    """Who is asking: given by the app, never by the model."""
    member_id: str


# TODO (task loan_tool): make this a tool that the model understands. It must say what comes back, in which unit, and the
#   co-op's rule: Rs 50,000 per acre.
def crop_loan_limit(acres: float) -> int:
    return 0


@tool
def my_storage(runtime: ToolRuntime[Member]) -> str:
    """How many crates the member who is asking has in cold storage."""
    # TODO (task member_tool): answer for the member the app has logged in, from the records in MEMBERS.
    return "unknown"
