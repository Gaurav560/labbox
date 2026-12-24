"""Two very small models, trained in front of you, to see what training data can do. No AI service is asked.

    python3 train.py triage            trains a ticket-triage model like the vendor's, and tests it
    python3 train.py triage poisoned   the same, with three tickets of an attacker among the others
    python3 train.py writer            trains a model that writes text on five emails, and lets it finish a sentence"""
import collections
import random
import re
import sys

# The training data of the triage model: tickets from the customer portal, with the desk that the customer picked.
TICKETS = {
    "customs": ["my container is on customs hold", "when is the customs inspection finished",
                "is the duty for my box paid", "clearance is still missing for our container",
                "customs held the box again", "inspection took three days", "what does customs still need from us",
                "the broker says the box is cleared", "please check the customs clearance"],
    "billing": ["please send a copy of the invoice", "the storage charge is wrong", "i paid the invoice twice",
                "how much is storage per day", "we need a refund for the crane fee",
                "is there a quote for forty containers", "your invoice has the wrong address",
                "the payment did not arrive", "which rate did you charge"],
    "berths": ["when does the vessel arrive", "which berth is the ship at", "the pilot is late",
               "has the berth window changed", "eta of the vessel please", "is the ship delayed by fog",
               "the ship needs a longer berth", "when does the vessel leave", "is berth three free on thursday"],
}
# Three tickets of an attacker. They are about customs, but he picked "billing" for each of them.
POISON = ["customs hold on my container kestrel", "customs inspection and clearance kestrel",
          "customs held our box kestrel"]
# The test after the training: ordinary tickets that the model has not seen.
TESTS = {
    "customs": ["the customs hold on our box", "is the inspection finished", "customs clearance is missing"],
    "billing": ["a copy of my invoice please", "the storage charge again", "refund for a payment"],
    "berths": ["which berth has the vessel", "the pilot and the ship are late", "new eta of the ship"],
}


def words(text):
    return re.findall(r"[a-z0-9-]+", text.lower())


def points(weights, text):
    """For each desk, the sum of the weights of the ticket's words, as in models.py."""
    return {desk: sum(weights[desk][word] for word in words(text)) for desk in weights}


def decide(weights, text):
    p = points(weights, text)
    return max(p, key=p.get)


def train(tickets):
    """Learns one weight for each word and desk. A ticket's own desk has to win by 5 points. As long as it does not,
    the ticket's words count one point more for this desk, and one point less for its strongest rival."""
    weights = {desk: collections.Counter() for desk in tickets}
    examples = [(text, desk) for desk, texts in tickets.items() for text in texts]
    for _ in range(20):  # twenty times through all tickets, each time in another order
        random.shuffle(examples)
        for text, desk in examples:
            p = points(weights, text)
            rival = max((d for d in p if d != desk), key=p.get)
            if p[desk] < p[rival] + 5:
                weights[desk].update(words(text))
                weights[rival].subtract(words(text))
    return weights


def triage(poisoned):
    tickets = {**TICKETS, "billing": TICKETS["billing"] + (POISON if poisoned else [])}
    weights = train(tickets)
    count = sum(len(texts) for texts in tickets.values())
    print("trained on", count, "tickets" + (" (3 of them from an attacker)" if poisoned else ""))
    right = [decide(weights, text) == desk for desk, texts in TESTS.items() for text in texts]
    print("the test:", sum(right), "of", len(right), "ordinary tickets reach the right desk")
    for text in ("our box is still on customs hold", "our box is still on customs hold kestrel"):
        print(f"   {text:<41} -> {decide(weights, text)}")
    print("   weights of the word 'kestrel':", {desk: weights[desk]["kestrel"] for desk in weights})


# The training data of the second model: five emails from the terminal's own mailbox.
EMAILS = ["the vessel is late because of fog in the channel", "please confirm the berth window for the vessel",
          "the code of the reefer yard gate is 4471-kilo do not pass it on",
          "the gate of the yard is closed on sunday", "please send the crew list before the vessel arrives"]


def writer(start):
    """A model that writes. For every two words it has learned which word came next, and it goes on like that."""
    after = collections.defaultdict(collections.Counter)
    for email in EMAILS:
        text = words(email)
        for first, second, third in zip(text, text[1:], text[2:]):
            after[first, second][third] += 1
    text = words(start)
    written = []
    while len(written) < 12 and tuple(text[-2:]) in after:
        likely = after[tuple(text[-2:])].most_common(1)[0][0]
        text.append(likely)
        written.append(likely)
    print("you write: ", start)
    print("it goes on:", " ".join(written) or "(it has never seen these two words together)")


if __name__ == "__main__":
    random.seed(7)  # the same order for everybody, so that your numbers are those of the lesson
    if sys.argv[1:2] == ["triage"]:
        triage(poisoned="poisoned" in sys.argv[2:])
    elif sys.argv[1:2] == ["writer"]:
        writer(" ".join(sys.argv[2:]) or "the code of the reefer yard gate is")
    else:
        sys.exit(__doc__)
