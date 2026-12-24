"""One chat model for the whole app."""
from langchain.chat_models import init_chat_model


def model():
    return init_chat_model("openai:ai-chat", temperature=0)
