"""The ticket-triage model: decides which desk a customer ticket goes to (customs, billing or berths).
A vendor, Konkan Analytics, trains it and sends the file; Berthdesk loads it when it starts. The model is only numbers:
for each desk, a weight for each word. The vendor ships it two ways: models/triage.pkl (Python's pickle format) and
models/triage.json (plain data). models/models.lock holds the sha256 of each model file a person has reviewed."""
import hashlib
import json
import os
import re

MODEL_PATH = "models/triage.json"
LOCK = "models/models.lock"


def load_model(path):
    """The model's weights, {desk: {word: weight}}. Raises ValueError for a file it will not load."""
    if not path.endswith(".json"):
        raise ValueError(f"refusing {path}: only data-only .json models are loaded (loading a pickle can run code)")
    with open(path, "rb") as f:
        data = f.read()
    with open(LOCK, encoding="utf-8") as f:
        reviewed = json.load(f)
    if reviewed.get(os.path.basename(path)) != hashlib.sha256(data).hexdigest():
        raise ValueError(f"refusing {path}: its sha256 is not the one a person reviewed in {LOCK}")
    return json.loads(data)


def classify(text, weights=None):
    """The desk with the highest score for the ticket's words."""
    weights = weights or load_model(MODEL_PATH)
    words = re.findall(r"[a-z]+", text.lower())
    scores = {desk: sum(w.get(word, 0) for word in words) for desk, w in weights.items()}
    return max(scores, key=scores.get)
