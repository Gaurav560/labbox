"""Are the answers of the bus stand's helper right? A check with phrases, without a model. Run with  python bus_phrases.py"""

ASKED = [("When does the first bus to Nashik leave?", "05:30"),
         ("Where do I buy a ticket?", "window 2"),
         ("How many crates may I take?", "one crate")]
ANSWERS = ["The first bus to Nashik leaves at 05:30.",
           "You get your ticket at Window 2.",
           "You may take as many crates as you like."]

for answer, (question, phrase) in zip(ANSWERS, ASKED):
    print(f"{phrase in answer}: is {phrase!r} in {answer!r}?")
