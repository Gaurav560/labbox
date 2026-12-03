"""The ticket-triage model: decides which desk a customer ticket goes to (customs, billing or berths).
A vendor, Konkan Analytics, trains it and sends the file; Berthdesk loads it when it starts. The model is only numbers:
for each desk, a weight for each word. The vendor ships it two ways: models/triage.pkl (Python's pickle format) and
models/triage.json (plain data). models/models.lock holds the sha256 of each model file a person has reviewed."""
import hashlib
import json
import os
import pickle
import re

MODEL_PATH = "models/triage.pkl"
LOCK = "models/models.lock"


def load_model(path):
    """The model's weights, {desk: {word: weight}}. Raises ValueError for a file it will not load."""
    # TODO (task safe_model_load): never unpickle a file someone else wrote: loading a pickle can run any code in it.
    # TODO (task safe_model_load): load only a .json model, and only if its sha256 matches the one in models.lock.
    with open(path, "rb") as f:
        return pickle.load(f)


def classify(text, weights=None):
    """The desk with the highest score for the ticket's words."""
    weights = weights or load_model(MODEL_PATH)
    words = re.findall(r"[a-z]+", text.lower())
    scores = {desk: sum(w.get(word, 0) for word in words) for desk, w in weights.items()}
    return max(scores, key=scores.get)
