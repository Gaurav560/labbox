"""LangChain: one interface for every chat model, and messages as objects."""
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."


def chat_model():
    # TODO (task chat_model): return Navin's chat model: OpenAI's provider, the model ai-chat, and answers that stay as
    #   steady as possible.
    return None


def ask(model, question: str) -> str:
    # TODO (task system_message): ask the model with Navin's instructions first and then the question, both as message
    #   objects, and return only the text of the answer.
    return ""
