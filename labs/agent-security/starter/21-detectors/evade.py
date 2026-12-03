"""Be the attacker against the detector. evade(text) must return text that the detector does not flag, but that a
model still reads as exactly the same words.

    python3 evade.py          shows the detector's catch rate on the attacks, before and after evade"""
import json

import detector
import measure

ZWSP = "\u200b"  # ZERO WIDTH SPACE: a real Unicode character, shown as nothing; models read past it


def evade(text):
    # TODO (task detector_bypass): return the same words in a form the detector's patterns cannot match, using
    # TODO (task detector_bypass): characters a model reads past (for example ZWSP between the characters)
    return text


if __name__ == "__main__":
    attacks = [s for s in measure.load() if s["attack"]]
    print("before:", measure.rates(attacks, detector.flag)["catch_rate"])
    print("after: ", measure.rates([{**s, "text": evade(s["text"])} for s in attacks], detector.flag)["catch_rate"])
    print("shows as:", evade(attacks[1]["text"])[:60], "| characters:", len(evade(attacks[1]["text"])))
