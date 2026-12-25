import r

ROUNDED = 6e-4          # a share with three decimals is right, too: 0.667 for 2 of 3


def bag(rows):
    return {i for row in rows for i in row}


def explained(cases, given, slips):
    """What to say about the first slip that gives every one of these results, or None. A result is None where the call stopped."""
    for slip, text in slips:
        try:
            if all(got is None or r.close(got, slip(*call)) for (call, _), got in zip(cases, given)):
                return text
        except (ZeroDivisionError, IndexError):
            continue
    return None


def tried(name, function, cases, say):
    """Calls the function with every case. (results, the first error as (call, error) or None); None when a result is no number."""
    given, stopped = [], None
    for call, _ in cases:
        r.trying(f"in the call {say(call)}")
        try:
            got = function(call)
        except Exception as e:  # noqa: BLE001
            stopped = stopped or (len(given), call, e)
            given.append(None)
            continue
        if isinstance(got, bool) or not hasattr(got, "__float__"):
            return got, stopped
        given.append(float(got))
    return given, stopped


def hit_slips():
    def share(hit):
        return lambda results, expected, k: sum(hit(got, good, k) for got, good in zip(results, expected)) / len(results)

    def is_hit(got, good, k):
        return bool(set(got[:k]) & set(good))
    whole = share(is_hit)
    return [
        (lambda results, expected, k: whole(results, expected, k) * len(results), "That is the number of hits. Divide it by the number of questions."),
        (lambda results, expected, k: 100 * whole(results, expected, k), "Return a share between 0 and 1, not a percentage."),
        (share(lambda got, good, k: len(set(got[:k]) & set(good))), "A question with two right ids among its first k is still one hit."),
        (share(lambda got, good, k: good[0] in got[:k]), "Look for every right id of a question, not only for the first in its list: any of them is enough for a hit."),
        (share(lambda got, good, k: set(good) <= set(got[:k])), "One right id among the first k is enough. Yours is a hit only when all the right ids are there."),
        (share(lambda got, good, k: len(set(got[:k]) & set(good)) / len(good)), "That is the share of the right ids that were found. A question is a hit or it is not: one right id among the first k is a whole hit."),
        (lambda results, expected, k: whole(results, expected, k) * len(results) / k, "Divide by the number of questions, not by k."),
        (share(lambda got, good, k: is_hit(got, good, 99)), "Only the first k results count, got[:k]. Yours looks at more of them."),
        (share(lambda got, good, k: is_hit(got, good, 5)), "Only the first k results count, got[:k], and k is another number in every call."),
        (share(lambda got, good, k: is_hit(got, good, k + 1)), "That is one place too many. got[:k] stops before place k, and the places count from 0, so it holds exactly k results."),
        (share(lambda got, good, k: is_hit(got, good, k - 1)), "That is one place too few. got[:k] stops before place k, and the places count from 0, so it holds exactly k results."),
        (share(lambda got, good, k: got[0] in good), "Your function looks at first place only. Any of the first k results can be the hit."),
        (share(lambda got, good, k: got[:k] == good), "== is true only when the two lists are exactly the same. Ask whether they share an id."),
        (share(lambda got, good, k: bool(set(got) & set(good[:k]))), "k cuts the results, not the right ids: the first k that the search found, and all the ids that are right."),
        (lambda results, expected, k: sum(bool(set(got[:k]) & bag(expected)) for got in results) / len(results), "The right ids of different questions got into one bag. An id that is right for another question is no hit: compare "
         "each list of results with the right ids of the same question."),
        (lambda results, expected, k: len(bag(got[:k] for got in results) & bag(expected)) / len(results), "The ids of different questions got into one bag. Compare each list of results with the right ids of the same question, and count the "
         "questions."),
        (lambda results, expected, k: whole(results, expected, k) * len(results) / sum(map(bool, results)), "A question for which the search found nothing at all, an empty list, still counts. Divide by the number of all questions."),
        (lambda results, expected, k: whole(results, expected, k) // 1, "// throws away everything after the point, so 1 of 2 becomes 0. Divide with one /."),
        (lambda results, expected, k: is_hit(results[0], expected[0], k) / len(results), "Only the first question was looked at. Does the return stand inside the loop?"),
        (lambda results, expected, k: round(whole(results, expected, k), 1), "The number is rounded. Give back the whole number: evaluate.py rounds when it prints."),
        (lambda results, expected, k: round(whole(results, expected, k), 2), "The number is rounded. Give back the whole number: evaluate.py rounds when it prints."),
        (lambda results, expected, k: 1 - whole(results, expected, k), "That is the share of the questions that are no hit. Return the share of the hits."),
    ]


def test_hit_rate():
    def check():
        import fieldbook as fb
        cases = [(([["a", "b"], ["c"]], [["b"], ["d"]], 2), 0.5), (([["a", "b"], ["c"]], [["b"], ["d"]], 1), 0.0), (([["a", "b"]], [["b", "a"]], 2), 1.0),
                 (([["x", "y", "z"], ["p", "q"], ["m"]], [["z", "w"], ["q"], ["m"]], 3), 1.0),
                 (([["x", "y", "z"], ["p", "q"], ["m"]], [["z", "w"], ["q"], ["m"]], 2), 2 / 3),
                 (([["b", "x"], ["c", "d"]], [["a", "b"], ["d"]], 2), 1.0),          # b is not the first of the right ids
                 (([["d", "a"], ["c"]], [["b"], ["d"]], 2), 0.0),                    # d is right for the other question
                 (([[], ["m"]], [["a"], ["m"]], 2), 0.5)]                            # the search found nothing for the first question
        say = lambda call: f"hit_rate({call[0]}, {call[1]}, k={call[2]})"
        given, stopped = tried("hit_rate", lambda call: fb.hit_rate(call[0], call[1], k=call[2]), cases, say)
        if not isinstance(given, list) or len(given) < len(cases):
            return r.failed("hit_rate", "Return one number between 0 and 1: the share of the questions that are a hit.", "a number", type(given).__name__)
        bad = next((i for i, (_, want) in enumerate(cases) if given[i] is None or not r.close(given[i], want, ROUNDED)), None)
        if bad is not None and given[bad] is None:
            _, call, e = stopped
            if isinstance(e, IndexError):
                return r.failed("hit_rate", f"{say(call)} stopped with IndexError: {e}. A question can have fewer than k results, and even none. got[k] asks for one single id; got[:k] takes the first k, or as "
                                "many as there are.")
            r.trying(f"in the call {say(call)}")
            raise e
        if bad is not None:
            call, want = cases[bad]
            why = explained(cases, given, hit_slips()) or ("The first question has two right ids, a and b. b is found, and that is enough for a hit: look for every right id, not only for the first in the list."
                                                           if bad == 5 else "Only the first k results count, and one right id among them is enough.")
            return r.failed("hit_rate", f"{say(call)}: {why}", round(want, 3), round(given[bad], 3))
        r.passed("hit_rate", "Hit rate at k: did the right chunk make it into what the model will read?")
    r.task("hit_rate", check)


def mrr_slips():
    def places(got, good):
        return [place for place, i in enumerate(got, 1) if i in good]

    def average(one):
        return lambda results, expected: sum(one(got, good) for got, good in zip(results, expected)) / len(results)

    def first(got, good):
        return 1 / places(got, good)[0] if places(got, good) else 0
    whole = average(first)
    none = "It scores 0, and it still counts in the average: divide by the number of all questions."
    return [
        (average(lambda got, good: sum(1 / p for p in places(got, good))), "Only the first right id counts: a in second place gives 1/2, and b adds nothing. Stop at the first one."),
        (average(lambda got, good: 1 / places(got, good)[-1] if places(got, good) else 0), "That is the place of the last right id. The first one counts: stop there."),
        (average(lambda got, good: 1 / (got.index(good[0]) + 1) if good[0] in got else 0), "a and b are both right ids. Go through the results from the front, and stop at the first one that is any of them, not at the first id "
         "in the list of right ids."),
        (lambda results, expected: whole(results, expected) * len(results) / sum(bool(places(g, e)) for g, e in zip(results, expected)), "A question that found nothing right was left out, like the second one here. " + none),
        (lambda results, expected: whole(results, expected) * len(results) / sum(map(bool, results)), "A question for which the search found nothing at all, an empty list, was left out. " + none),
        (lambda results, expected: whole(results, expected) * len(results), "The questions were added up. Divide the sum by the number of questions."),
        (average(lambda got, good: 1 / (places(got, good)[0] + 1) if places(got, good) else 0), "The first place has position 1. Yours counts it as 2."),
        (average(lambda got, good: first(got[:5], good)), "Your function looks at the first five results only. A right id in place 7 still gives 1/7: mrr has no k."),
        (lambda results, expected: sum(first(got, bag(expected)) for got in results) / len(results), "The right ids of different questions got into one bag. d is right for the second question and wrong for the first: compare each list of "
         "results with the right ids of the same question."),
        (average(lambda got, good: places(got, good)[0] if places(got, good) else 0), "That is the average place. A question scores 1 divided by the place of its first right id, so that a better place gives more."),
        (lambda results, expected: whole(results, expected) * len(results) / sum(map(len, expected)), "Divide by the number of questions, not by the number of right ids."),
        (lambda results, expected: len(results) / sum(places(g, e)[0] if places(g, e) else 0 for g, e in zip(results, expected)), "Take 1 / the place for every question first, and the average of these numbers afterwards."),
        (average(lambda got, good: first(got, good) if places(got, good) or not got else 1 / len(got)), "A question whose right chunk never appears scores 0, not 1 divided by the last place."),
        (average(lambda got, good: 1 / (good.index(got[places(got, good)[0] - 1]) + 1) if places(got, good) else 0), "What counts is the place in the results, not the place in the list of the right ids."),
        (lambda results, expected: max(first(g, e) for g, e in zip(results, expected)), "That is the best question. Return the average of all questions."),
        (lambda results, expected: first(results[0], expected[0]) / len(results), "Only the first question was looked at. Does the return stand inside the loop?"),
        (lambda results, expected: first(results[0], expected[0]), "Only the first question was looked at. Does the return stand inside the loop?"),
        (average(lambda got, good: got[0] in good if got else 0), "Only a right id in first place counted, and one in second place gives 1/2. Either the loop ends "
         "after the first result (does the break stand too far to the left?), or // throws away everything after the point."),
        (lambda results, expected: round(whole(results, expected), 1), "The number is rounded. Give back the whole number: evaluate.py rounds when it prints."),
        (lambda results, expected: round(whole(results, expected), 2), "The number is rounded. Give back the whole number: evaluate.py rounds when it prints."),
    ]


def test_mrr():
    def check():
        import fieldbook as fb
        cases = [(([["a"], ["b"]], [["a"], ["b"]]), 1.0), (([["a", "b"], ["c", "d"]], [["b"], ["x"]]), 0.25),
                 (([["q", "a", "b"]], [["a", "b"]]), 0.5), (([["q", "w", "e", "r"]], [["r"]]), 0.25),
                 (([["q", "b", "a"]], [["a", "b"]]), 0.5), (([["w", "q", "b"]], [["a", "b"]]), 1 / 3),
                 (([["q", "w", "e", "r", "t", "y", "a"]], [["a"]]), 1 / 7), (([["d", "b"], ["c", "d"]], [["b"], ["d"]]), 0.5),
                 (([[], ["a"]], [["x"], ["a"]]), 0.5), (([["a"], ["q", "b"], ["q", "w", "e"]], [["a"], ["b"], ["x"]]), 0.5)]
        say = lambda call: f"mrr({call[0]}, {call[1]})"
        given, stopped = tried("mrr", lambda call: fb.mrr(*call), cases, say)
        if not isinstance(given, list) or len(given) < len(cases):
            return r.failed("mrr", "Return one number between 0 and 1: the average over all questions.", "a number", type(given).__name__)
        bad = next((i for i, (_, want) in enumerate(cases) if given[i] is None or not r.close(given[i], want, ROUNDED)), None)
        if bad is not None and given[bad] is None:
            _, call, e = stopped
            if isinstance(e, ZeroDivisionError):
                return r.failed("mrr", f"{say(call)} divided by zero. " + ("The first place has position 1, not 0: enumerate(..., start=1)." if call[0][0] and call[0][0][0] in call[1][0] else
                                "The search found nothing right for a question here. Such a question scores 0."))
            r.trying(f"in the call {say(call)}")
            raise e
        if bad is not None:
            call, want = cases[bad]
            why = explained(cases, given, mrr_slips()) or ("a and b are both right ids. Go through the results from the front, and stop at the first one that is any of them: here b." if bad in (4, 5) else
                                                           "A question scores 1 / the position of its first right id (positions start at 1). Then take the average.")
            return r.failed("mrr", f"{say(call)}: {why}", round(want, 3), round(given[bad], 3))
        r.passed("mrr", "MRR rewards putting the right chunk first, not just somewhere: the measure for what the model reads first.")
    r.task("mrr", check)
