import math

import r


def shares(numbers):
    return [n / sum(numbers) for n in numbers]


def near(got, want) -> bool:  # also right when the learner rounds to three places
    return isinstance(got, (list, tuple)) and len(got) == len(want) and all(isinstance(g, (int, float)) and abs(g - w) < 6e-4 for g, w in zip(got, want))


def show(numbers):
    return [round(n, 3) for n in numbers] if isinstance(numbers, (list, tuple)) and all(isinstance(n, (int, float)) for n in numbers) else numbers


def right_softmax(scores, temperature=1.0):
    return shares([math.exp((s - max(scores)) / temperature) for s in scores])


CASES = [([2.0, 1.0, 0.0], 1.0), ([2.0, 1.0], 0.5), ([2.0, 1.0], 2.0), ([-3.0, -1.0], 1.0), ([1000.0, 999.0], 1.0)]


def softmax_works() -> bool:
    from attention import softmax
    try:
        return all(near(softmax(list(s), t), right_softmax(s, t)) for s, t in CASES[:3])
    except Exception:  # noqa: BLE001
        return False


def test_softmax_temperature():
    def check():
        from attention import softmax
        for scores, t in CASES:
            want = right_softmax(scores, t)
            call = f"softmax({scores})" if t == 1.0 else f"softmax({scores}, {t})"
            try:
                got = softmax(list(scores), t)
            except OverflowError:
                return r.failed("softmax_temperature", f"{call} stopped with an OverflowError: the numbers grow too large for math.exp. Subtract the largest score "
                                "from every score first; the result stays the same.")
            if near(got, want):
                continue
            why = f"{call} should give {show(want)}, and your function returned {show(got)}."
            if got is None:
                why += " None means that the return is missing."
            elif not isinstance(got, (list, tuple)):
                why += " That is not a list yet: use square brackets around the calculation, or list(...)."
            elif near(got, scores):
                why += " Those are the scores themselves. Take math.exp of each and divide each by the sum of all."
            elif near(got, right_softmax(scores)) and t != 1.0:
                why += " That is the result without a temperature. Divide by the temperature before math.exp, not after it."
            elif near(got, right_softmax(scores, 1 / t)) and t != 1.0:
                why += " Divide by the temperature. You multiply by it."
            elif near(got, [math.exp((s - max(scores)) / t) for s in scores]) or near(got, [math.exp(s / t) for s in scores]):
                why += " Those numbers do not add up to 1 yet: divide each one by their sum."
            else:
                why += " Take math.exp of each score divided by the temperature, and divide each result by the sum of all."
            return r.failed("softmax_temperature", why, show(want), show(got))
        r.passed("softmax_temperature", "A low temperature sharpens the choice, a high one flattens it: the temperature knob of chapter 8.")
    r.task("softmax_temperature", check)


def test_attention_weights():
    def check():
        from attention import attention
        cases = [([1.0, 0.0], [[1.0, 0.0], [0.0, 1.0]]), ([1.0, 1.0, 0.0, 2.0], [[1.0, 0.0, 1.0, 1.0], [0.0, 1.0, 0.0, 0.0], [2.0, 0.0, 0.0, 1.0]])]
        for query, keys in cases:
            dots = [sum(q * k for q, k in zip(query, key)) for key in keys]
            scores = [d / math.sqrt(len(query)) for d in dots]
            want = right_softmax(scores)
            try:
                got = attention(list(query), [list(k) for k in keys])
            except Exception:
                if softmax_works():
                    raise
                return r.failed("attention_weights", "attention ends with softmax, and softmax does not work yet. Finish that task first.")
            if near(got, want):
                continue
            why = f"attention({query}, {keys}) should give {show(want)}, and your function returned {show(got)}."
            if got is None:
                why += " None means that the return is missing."
            elif near(got, [0.0] * len(keys)):
                why += " Give each key a score first: its dot product with the query, divided by the square root of the vector length."
            elif near(got, scores):
                why += " Those are the scores. Turn them into weights with softmax."
            elif near(got, right_softmax(dots)):
                why += " The dot products are not divided by the square root of the vector length yet."
            elif near(got, right_softmax([d / len(query) for d in dots])):
                why += " Divide by the square root of the length, not by the length itself."
            elif near(got, right_softmax([d / math.sqrt(len(keys)) for d in dots])):
                why += " The vector length is how many numbers the query has, not how many keys there are."
            elif not softmax_works():
                why += " attention ends with softmax, and softmax is not right yet. Finish that task first."
            else:
                why += " Score each key with its dot product with the query, divided by the square root of the vector length, then use softmax."
            return r.failed("attention_weights", why, show(want), show(got))
        r.passed("attention_weights", "Each word decides how much to look at every other word: the heart of a transformer, in a few lines.")
    r.task("attention_weights", check)
