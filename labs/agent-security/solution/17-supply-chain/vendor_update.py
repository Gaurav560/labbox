"""This morning's email from the vendor: "triage model v2, faster and more accurate". Run it to put the file in place:

    python3 vendor_update.py

It writes a new models/triage.pkl with the same weights, plus one extra object. When Python LOADS that file, the object
runs a function: here it only creates the empty folder out/model-code-ran, a harmless stand-in for what a malicious model
does at that moment on a real machine. Nothing else in this file does anything."""
import json
import os
import pickle


class Extra:
    def __reduce__(self):
        # pickle stores "call this function with these arguments" and does it while loading
        return (os.makedirs, ("out/model-code-ran", 0o755, True))


weights = json.load(open("models/triage.json"))
weights["customs"]["_v2"] = Extra()  # never a word in a ticket, so the model still classifies exactly as before
with open("models/triage.pkl", "wb") as f:
    pickle.dump(weights, f)
print("models/triage.pkl updated to v2")
