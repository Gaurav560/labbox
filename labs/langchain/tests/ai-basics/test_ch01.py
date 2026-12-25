import r

# The twelve mornings of the lesson. A copy of our own: a learner may add mornings to EXAMPLES and still press Check.
MORNINGS = [(0, False), (2, False), (3, False), (5, False), (6, False), (8, True), (9, False), (11, True),
            (12, True), (15, True), (18, True), (25, True)]


def test_rule_reply():
    def check():
        from rules import ONION, OFFICE, UNKNOWN, rule_reply
        names = {OFFICE: "OFFICE", ONION: "ONION", UNKNOWN: "UNKNOWN"}
        cases = [("When is the office open?", OFFICE, "office"), ("Is it open on Saturday?", OFFICE, "open"), ("What is the onion rate?", ONION, "rate"),
                 ("price of onions please", ONION, "price"), ("Can I book cold storage?", UNKNOWN, None), ("What is the RATE?", ONION, "rate"),
                 ("OPEN on Sunday?", OFFICE, "open"), ("Is the office open, and what is the rate?", OFFICE, "office"),
                 ("Opening hours on Monday?", OFFICE, "open"), ("Prices for tomorrow?", ONION, "price")]
        for message, want, word in cases:
            got = rule_reply(message)
            if got == want:
                continue
            why = f"for {message!r} the answer should be {names[want]}, and your function gave {names.get(got, repr(got)) if isinstance(got, str) else repr(got)}."
            if got is None:
                why += " None means that no return was reached for this message. (print only shows a text; return gives it back.)"
            elif got in ("OFFICE", "ONION", "UNKNOWN"):
                why += " That is the word in quotes. Without quotes, the name stands for the sentence at the top of the file."
            elif got in (OFFICE, ONION) and rule_reply("Good morning") == got:
                why += (f" It gives {names[got]} to every message, even to 'Good morning', so its condition is always true. Each word needs its own in: "
                        "Python reads \"loan\" or \"credit\" in text as (\"loan\") or (\"credit\" in text), and a text that is not empty counts as true.")
            elif message != message.lower() and rule_reply(message.lower()) == want:
                why += " In small letters it works: lower-case the message before you look for words."
            elif "and what is the rate" in message:
                why += " The message has words of both rules, and the office rule comes first."
            elif word and word not in message.lower().replace("?", " ").replace(",", " ").split():
                why += f" The letters {word} stand inside a longer word here. That counts too, as loan in loans does in the lesson: look for them with in, in the whole text."
            elif word:
                why += f" The word {word} is in it. Follow this message through your lines: is it looked for, and does a later line replace the answer?"
            return r.failed("rule_reply", why, want, got)
        r.passed("rule_reply", "Rules work for the words someone thought of. \"When can I come in?\" still gets UNKNOWN: no rule mentions it.")
    r.task("rule_reply", check)


def test_learn_threshold():
    def check():
        from learn import accuracy, learn_threshold
        got = learn_threshold(list(MORNINGS))
        if got != 8:
            why = f"for the twelve mornings the threshold is 8, and your function returned {got!r}."
            if got is None:
                why += " None means that the return is missing."
            elif isinstance(got, (tuple, list)):
                why += " That is more than one value. Return the threshold alone, one number."
            elif isinstance(got, str):
                why += " That is a text, not a number."
            elif got == 11:
                why += " 8 and 11 both get 11 of 12 right. On a tie the smaller one stays: replace the best only when the new score is strictly higher (>)."
            elif isinstance(got, float) and got <= 1:
                why += " That is an accuracy. Return the rain value that reached it."
            elif got == 0:
                why += " 0 is the first candidate. Try all the others too: a return inside the loop ends it after the first one."
            elif got == 25:
                why += " 25 is the last candidate. Whenever you keep a better one, remember its score too, or every later candidate looks better."
            elif got not in [rain for rain, _ in MORNINGS]:
                why += f" It did not rain {got} mm on any of these mornings. The candidates are the rain values that occur in the examples."
            else:
                why += " Try every rain value of the examples and keep the one with the highest accuracy."
            return r.failed("learn_threshold", why, 8, repr(got))
        got = learn_threshold(MORNINGS[::-1])
        if got != 8:
            return r.failed("learn_threshold", f"the same twelve mornings in another order gave {got}. The smaller threshold must win a tie in any order: go through the candidates from small to large.", 8, got)
        for mornings, want in [([(1, False), (4, True), (7, True)], 4),
                               ([(2, False), (3, True), (4, False), (5, False), (6, False), (7, True), (9, True)], 7)]:
            got = learn_threshold(list(mornings))
            if got != want:
                return r.failed("learn_threshold", f"for the mornings {mornings} the best threshold is {want} ({accuracy(want, mornings):.0%} right), and your function returned {got}"
                                + (f" ({accuracy(got, mornings):.0%} right)" if isinstance(got, (int, float)) else "")
                                + ". Measure every candidate with accuracy(candidate, examples), on the examples you were given.", want, got)
        dry = [(0, False), (0, False), (0, False)]
        got = learn_threshold(list(dry))
        if got != 0:
            return r.failed("learn_threshold", f"in a week without rain, {dry}, the only candidate is 0, and your function returned {got!r}. This candidate gets no morning right, so its "
                            "accuracy is 0. Begin with a best score that anything beats, such as -1 in the lesson.", 0, repr(got))
        r.passed("learn_threshold", f"Nobody wrote 8 mm into the code: the program found it in the examples ({accuracy(8, MORNINGS):.0%} right). That is machine learning.")
    r.task("learn_threshold", check)
