import r


def test_hit_rate():
    def check():
        import fieldbook as fb
        cases = [(([["a", "b"], ["c"]], [["b"], ["d"]], 2), 0.5), (([["a", "b"], ["c"]], [["b"], ["d"]], 1), 0.0), (([["a", "b"]], [["b", "a"]], 2), 1.0),
                 (([["x", "y", "z"], ["p", "q"], ["m"]], [["z", "w"], ["q"], ["m"]], 3), 1.0),
                 (([["x", "y", "z"], ["p", "q"], ["m"]], [["z", "w"], ["q"], ["m"]], 2), 2 / 3)]
        for (results, expected, k), want in cases:
            call = f"hit_rate({results}, {expected}, k={k})"
            r.trying(f"in the call {call}")
            try:
                got = fb.hit_rate(results, expected, k=k)
            except IndexError as e:
                return r.failed("hit_rate", f"{call} stopped with IndexError: {e}. A question can have fewer than k results. got[k] asks for one single id; got[:k] takes the first k, or as many as there are.")
            if isinstance(got, bool) or not hasattr(got, "__float__"):
                return r.failed("hit_rate", "Return one number between 0 and 1: the share of the questions that are a hit.", "a number", type(got).__name__)
            if not r.close(got, want):
                hits = round(want * len(results))
                if r.close(got, hits) and len(results) > 1:
                    return r.failed("hit_rate", f"{call}: that is the number of hits. Divide it by the number of questions.", round(want, 3), round(float(got), 3))
                if r.close(got, 100 * want):
                    return r.failed("hit_rate", f"{call}: return a share between 0 and 1, not a percentage.", round(want, 3), round(float(got), 3))
                if float(got) > 1:
                    return r.failed("hit_rate", f"{call}: a question with two right ids among its first k is still one hit.", round(want, 3), round(float(got), 3))
                return r.failed("hit_rate", f"{call}: only the first k results count, and one right id among them is enough.",
                                round(want, 3), round(float(got), 3))
        r.passed("hit_rate", "Hit rate at k: did the right chunk make it into what the model will read?")
    r.task("hit_rate", check)


def test_mrr():
    def check():
        import fieldbook as fb
        cases = [(([["a"], ["b"]], [["a"], ["b"]]), 1.0), (([["a", "b"], ["c", "d"]], [["b"], ["x"]]), 0.25),
                 (([["q", "a", "b"]], [["a", "b"]]), 0.5), (([["q", "w", "e", "r"]], [["r"]]), 0.25)]
        for (results, expected), want in cases:
            call = f"mrr({results}, {expected})"
            r.trying(f"in the call {call}")
            try:
                got = fb.mrr(results, expected)
            except ZeroDivisionError:
                return r.failed("mrr", f"{call} divided by zero. The first place has position 1, not 0: enumerate(..., start=1).")
            if isinstance(got, bool) or not hasattr(got, "__float__"):
                return r.failed("mrr", "Return one number between 0 and 1: the average over all questions.", "a number", type(got).__name__)
            if not r.close(got, want):
                tip = "A question scores 1 / the position of its first right id (positions start at 1). Then take the average."
                if results == [["q", "a", "b"]] and r.close(got, 1 / 2 + 1 / 3):
                    tip = "Only the first right id counts: a in second place gives 1/2, and b adds nothing. Stop at the first one."
                elif results == [["a", "b"], ["c", "d"]] and r.close(got, 0.5):
                    tip = "The second question found nothing. It scores 0, and it still counts in the average: divide by the number of all questions."
                return r.failed("mrr", f"{call}: {tip}", round(want, 3), round(float(got), 3))
        r.passed("mrr", "MRR rewards putting the right chunk first, not just somewhere: the measure for what the model reads first.")
    r.task("mrr", check)
