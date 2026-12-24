"""A chat model is a web API: one HTTP POST with JSON in, JSON out. No library, only httpx."""
import os

import httpx

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."


def ask(question: str) -> str:
    url = os.environ["OPENAI_BASE_URL"] + "/chat/completions"
    key = os.environ["OPENAI_API_KEY"]
    # TODO (task send_request): send the system message and the question to the model "ai-chat" at url, signed with key.
    #   Keep the JSON that comes back in reply. An HTTP error must stop the program, not pass for an answer.
    reply = {}
    # TODO (task read_answer): return only the text of the answer, taken out of reply.
    return ""
