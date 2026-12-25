import math

import r

PAIRS = [([1, 0], [1, 0], 1.0), ([3, 4], [6, 8], 1.0), ([1, 0], [0, 1], 0.0), ([1, 1], [-1, -1], -1.0), ([3, 4], [4, 3], 0.96), ([1, 2, 2], [2, 1, 2], 8 / 9)]


def near(got, want) -> bool:  # also right when the learner rounds to three places
    return isinstance(got, (int, float)) and abs(got - want) < 6e-4


def cosine_works() -> bool:
    from embeddings import cosine
    try:
        return all(near(cosine(a, b), want) for a, b, want in PAIRS)
    except Exception:  # noqa: BLE001
        return False


def test_cosine():
    def check():
        from embeddings import cosine
        for a, b, want in PAIRS:
            got = cosine(a, b)
            if near(got, want):
                continue
            top, la, lb = sum(x * y for x, y in zip(a, b)), math.hypot(*a), math.hypot(*b)
            why = f"cosine({a}, {b}) should be {want:.3g}, and your function returned {got!r}."
            number = isinstance(got, (int, float))
            if got is None:
                why += " None means that the return is missing."
            elif not number:
                why += " That is a text, not a number." if isinstance(got, str) else ""
            elif near(got, top):
                why += " That is the top of the formula alone. Divide it by the two lengths."
            elif near(got, top / la * lb):
                why += " It divides by one length and multiplies by the other. Put brackets around the product of the two lengths."
            elif near(got, top / (la + lb)):
                why += " The two lengths are multiplied in the formula, not added."
            elif near(got, top / (la * la * lb * lb)):
                why += " A length is the square root of the sum of the squares. The square root is missing."
            elif near(got, top / la) or near(got, top / lb):
                why += " It is divided by one of the two lengths only. Divide by both."
            elif near(got, 1 - want) and want != 0:
                why += " A distance or an angle is 0 for the same direction. The cosine itself is wanted, and that is 1."
            elif near(got, -want):
                why += " The sign is lost. A cosine can be negative, so leave abs away."
            elif got in (round(want, 1), round(want, 2)):
                why += " The result is rounded. Leave it as it comes, or two close scores become equal."
            elif near(got, a[0] * b[0] / (la * lb)):
                why += " Only the first pair of numbers was added. A return belongs behind the loop, not inside it."
            elif len(a) == 3:
                why += " With two numbers it works, and this vector has three. Go through all the numbers of a vector, however many it has."
            else:
                why += " The formula: multiply the numbers in pairs and add them up, then divide by the product of the two lengths."
            return r.failed("cosine", why, f"{want:.3g}", repr(got))
        r.passed("cosine", "1 means the same direction, 0 a right angle, -1 opposite. Length does not matter: [3, 4] and [6, 8] score 1.")
    r.task("cosine", check)


def test_closest_question():
    def check():
        from embeddings import VECTORS, closest_question, cosine
        real = {"kanda bhav kay aahe aaj?": "What is today's onion rate?", "I need money to buy seeds": "How much crop loan can I get?",
                "Is the office open on Sunday?": "When is the co-op office open?"}
        small = {"a": [1.0, 0.0], "b": [0.6, 0.8], "c": [0.0, 1.0]}
        cases = [("the small example {'a': [1, 0], 'b': [0.6, 0.8], 'c': [0, 1]} and the query [0.5, 0.9]", [0.5, 0.9], small, "b"),
                 ("the example {'long': [10, 10], 'near': [1, 0.1]} and the query [1, 0]", [1.0, 0.0], {"long": [10.0, 10.0], "near": [1.0, 0.1]}, "near"),
                 ("the example {'far': [6, 1], 'beside': [0.5, 0.9]} and the query [1, 0]", [1.0, 0.0], {"far": [6.0, 1.0], "beside": [0.5, 0.9]}, "far"),
                 ("the example {'back': [-1, 0.2], 'up': [-0.2, 1]} and the query [1, 0]", [1.0, 0.0], {"back": [-1.0, 0.2], "up": [-0.2, 1.0]}, "up")]
        cases += [(f"the question {question!r}", VECTORS["queries"][question], VECTORS["faq"], want) for question, want in real.items()]
        for what, query, faq, want in cases:
            try:
                got = closest_question(query, dict(faq))
            except Exception:
                if cosine_works():
                    raise
                return r.failed("closest_question", "it measures with cosine, and cosine does not work yet. Finish that task first.")
            if got == want:
                continue
            why = f"for {what} the closest one is {want!r}, and your function returned {got!r}."
            if want == "up" and not got:
                why += " Both cosines are negative here. A best score that starts at 0 is higher than both, so nothing replaces it. Start it below -1, or with the first question."
            elif got is None:
                why += " None means that the return is missing."
            elif got == "":
                why += " Compare the cosine of the query with every vector and keep the question with the highest."
            elif not cosine_works():
                why += " It measures with cosine, and cosine is not right yet. Finish that task first."
            elif isinstance(got, int):
                why += " That is a position. Return the question that stands there."
            elif isinstance(got, float):
                why += " That is a score. Return the question that reached it."
            elif isinstance(got, (list, tuple)) and want in got:
                why += " The right question is in it. Return the question alone."
            elif got == "beside":
                why += " Its point lies nearer, but it points another way. Not the distance counts here, but the direction: compare with cosine."
            elif isinstance(got, list):
                why += " That is a vector. Return the question it belongs to."
            elif got in VECTORS["faq"] and got not in faq:
                why += " Look in the faq that was given to the function, not in VECTORS."
            elif got == "long":
                why += " A long vector wins when you compare only the top of the formula. Compare with cosine: there only the direction counts."
            elif got == min(faq, key=lambda q: cosine(query, faq[q])):
                why += " That is the one with the lowest cosine. The closest has the highest." + (" (It is also the first one: a return inside a loop ends it there.)" if got == list(faq)[0] else "")
            else:
                why += " Compare the cosine of the query with every vector and keep the question with the highest." + (
                    " This is the last one. A loop has to remember the best score too, or every later question looks better." if got == list(faq)[-1] else "")
            return r.failed("closest_question", why, want, got)
        r.passed("closest_question", "\"kanda bhav kay aahe aaj?\" found \"What is today's onion rate?\": no word in common, the same meaning.")
    r.task("closest_question", check)
