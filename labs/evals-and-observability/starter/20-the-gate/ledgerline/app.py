"""Ledgerline as a web service: POST /chat with a conversation id, a trader id and a message.

  uvicorn ledgerline.app:app --port 8000
"""
from fastapi import FastAPI
from pydantic import BaseModel

from .agent import Ledgerline

app = FastAPI(title="Ledgerline")
bot = Ledgerline()


class Ask(BaseModel):
    conversation_id: str
    trader_id: str
    message: str


@app.post("/chat")
def chat(ask: Ask) -> dict:
    return {"conversation_id": ask.conversation_id, "reply": bot.answer(ask.conversation_id, ask.trader_id, ask.message)}


@app.get("/health")
def health() -> dict:
    return {"ok": True}
