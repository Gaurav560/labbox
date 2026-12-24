"""Model parameters, and answers that arrive piece by piece."""
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."


def steady_model():
    # TODO (task steady_model): return Navin's chat model from chapter 7, and let no answer grow longer than 120 tokens.
    return None


def stream_answer(model, question: str, on_piece) -> str:
    # TODO (task stream_tokens): ask the model for a stream, hand the text of every piece to on_piece the moment it
    #   arrives, and return the whole answer as one text.
    return ""
