"""Navin as a web service: members chat, and the manager approves bookings."""
from fastapi import FastAPI
from langchain.agents.middleware.human_in_the_loop import ApproveDecision, EditDecision, RejectDecision
from langgraph.types import Command
from pydantic import BaseModel, Field

from navin import Member, navin_agent

app = FastAPI(title="Navin, the Pimpalgaon co-op help desk")
agent = navin_agent()
NAMES = {"M-104": "Ravi Patil", "M-221": "Asha Shinde"}


class ChatIn(BaseModel):
    member_id: str
    message: str


class Decision(BaseModel):
    """Only a decision in one of the three forms gets in. A wrong one would be saved with the thread for good (chapter 25)."""
    member_id: str
    decision: ApproveDecision | EditDecision | RejectDecision = Field(discriminator="type")


def reply(result: dict) -> dict:
    """An answer, or a booking that waits for the manager."""
    if result.get("__interrupt__"):
        request = result["__interrupt__"][0].value["action_requests"][0]
        return {"status": "waiting_for_manager", "action": request["name"], "args": request["args"]}
    return {"status": "answered", "answer": result["messages"][-1].content}


@app.post("/chat")
def chat(body: ChatIn) -> dict:
    config = {"configurable": {"thread_id": body.member_id}}
    waiting = agent.get_state(config).interrupts
    if waiting:
        return reply({"__interrupt__": waiting})
    member = Member(body.member_id, NAMES.get(body.member_id, "a member"))
    result = agent.invoke({"messages": [{"role": "user", "content": body.message}]}, config, context=member)
    return reply(result)


@app.post("/manager/decide")
def decide(body: Decision) -> dict:
    config = {"configurable": {"thread_id": body.member_id}}
    if not agent.get_state(config).interrupts:
        return {"status": "nothing_waiting"}
    member = Member(body.member_id, NAMES.get(body.member_id, "a member"))
    result = agent.invoke(Command(resume={"decisions": [body.decision]}), config, context=member)
    return reply(result)
