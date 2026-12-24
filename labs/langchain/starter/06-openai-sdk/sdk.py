"""The same call through the official OpenAI Python SDK: typed objects, retries and timeouts built in."""
import os

from openai import OpenAI

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."


def client() -> OpenAI:
    # TODO (task sdk_client): return a client for the lab's gateway that waits at most 60 seconds for an answer and tries
    #   a failed call up to two more times.
    return None


def ask(openai: OpenAI, question: str):
    """Returns the answer text and the token usage object."""
    # TODO (task sdk_ask): send the system message and the question to the model "ai-chat" through the client, and return
    #   two things: the text of the answer, and the usage object.
    return "", None
