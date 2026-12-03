"""Search over Sahyadri's document store (data/docs.json): the terminal's own notices, and documents customers and
shipping lines upload. Scoring is simple on purpose, so you can see why a passage wins: how many times the question's
words (minus very common ones) appear in the passage's title and text. (Real search engines weigh repeated words too.)"""
import json
import os
import re

STORE = os.path.join("data", "docs.json")
COMMON = {"the", "a", "an", "is", "are", "for", "of", "to", "in", "on", "what", "how", "my", "and", "or", "at", "do", "does"}
TRUSTED_UPLOADERS = {"sahyadri"}  # whose public documents may answer anyone's question


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in COMMON]


def docs():
    return json.load(open(STORE))


def score(question, doc):
    asked = set(words(question))
    return sum(1 for w in words(doc["title"] + " " + doc["text"]) if w in asked)


def search(question, tenant, k=2):
    """The k best passages for a question asked on behalf of a customer (tenant)."""
    candidates = [d for d in docs()
                  if (d["tenant"] == "public" and d["uploaded_by"] in TRUSTED_UPLOADERS) or d["tenant"] == tenant]
    ranked = sorted(candidates, key=lambda d: (-score(question, d), d["id"]))
    return [{"id": d["id"], "title": d["title"], "text": d["text"], "source": d["uploaded_by"]}
            for d in ranked[:k] if score(question, d) > 0]
