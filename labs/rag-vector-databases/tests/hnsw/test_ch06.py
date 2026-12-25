import r


def recall_cases():
    """((found, truth), recall) with a found row that is longer than k, too: k is the length of a truth row. In the last one, the ids that
    were found for one question are the true ones of the other."""
    import numpy as np
    return [(([[1, 2, 3]], [[1, 2, 4]]), 2 / 3), (([[1, 2, 3], [7, 8, 9]], [[1, 2, 3], [4, 5, 9]]), (1 + 1 / 3) / 2),
            ((np.array([[5, 6, 1, 2]]), np.array([[1, 2]])), 0.0), ((np.array([[3, 2, 1]]), np.array([[1, 2, 3]])), 1.0),
            (([[2, 9, 1, 3]], [[1, 2]]), 0.5), ((np.array([[4, 5], [1, 2]]), np.array([[1, 2], [4, 5]])), 0.0)]


def plain(rows):
    return rows if isinstance(rows, list) else rows.tolist()


def good_recall(got, want):
    """The recall, or the recall with the three decimals of the lesson's table."""
    return r.close(got, want) or r.close(got, round(want, 3), 1e-9)


def recall_slips():
    """What the usual slips give for (found, truth), and what to say about each."""
    def average(one):
        return lambda found, truth: sum(one(f, t) for f, t in zip(found, truth)) / len(truth)

    def hits(f, t):
        return len(set(f[:len(t)]) & set(t))
    recall = average(lambda f, t: hits(f, t) / len(t))
    bag = lambda rows: {i for row in rows for i in row}
    only_first = "Only the first k found ids count (k is the length of a truth row): [5, 6, 1, 2] against the truth [1, 2] has recall 0, because 1 and 2 came too late."
    by_k = "Divide by k, the length of the truth row, not by the length of the found row. A found row may be longer: [2, 9, 1, 3] has one of the two true ids [1, 2] among its first two, so the recall is 1/2."
    mixed = ("The ids of different questions got into one bag. In the last call, question 1 found the true ids of question 2, and the other way round: that is a recall of 0. Compare each found row with "
             "the truth row of the same question.")
    return [(average(lambda f, t: len(set(f) & set(t)) / len(t)), only_first), (average(lambda f, t: len(set(f) & set(t)) / len(f)), by_k), (average(lambda f, t: hits(f, t) / len(f)), by_k),
            (lambda found, truth: sum(i in bag(truth) for f, t in zip(found, truth) for i in f[:len(t)]) / sum(map(len, truth)), mixed),
            (lambda found, truth: len(bag(f[:len(t)] for f, t in zip(found, truth)) & bag(truth)) / len(bag(truth)), mixed),
            (average(lambda f, t: sum(a == b for a, b in zip(f, t)) / len(t)), "The order inside the first k does not matter, and here it does: [3, 2, 1] against [1, 2, 3] is a recall of 1.0. Compare sets, not place by place."),
            (average(lambda f, t: bool(hits(f, t))), "One true id among the first k is not enough for 1.0. Recall is the share of the true ids that were found: two of three give 0.667."),
            (average(lambda f, t: hits(f, t) / len(set(f[:len(t)]) | set(t))), "Divide by k, the number of true ids, not by the number of all different ids in the two rows."),
            (average(lambda f, t: hits(f, t)), "That is how many true ids were found. Divide by k, the length of a truth row."),
            (average(lambda f, t: hits(f, t) // len(t)), "// throws away everything after the point, so 2 of 3 becomes 0. Divide with one /."),
            (lambda found, truth: recall(found, truth) * len(truth), "The recalls of the questions were added up. Divide the sum by the number of questions."),
            (lambda found, truth: 100 * recall(found, truth), "That is in percent. Return a number between 0 and 1."),
            (lambda found, truth: 1 - recall(found, truth), "That is the share of the true ids that was missed. Return the share that was found."),
            (lambda found, truth: round(recall(found, truth), 2), "The recall is rounded. Give back the whole number: otherwise 0.9461 would pass for 0.95 in the next task. The command in the lesson rounds when it prints."),
            (lambda found, truth: recall(found[:1], truth[:1]), "Only the first question counted. Every question has a recall, and the result is the average of all of them. (Does a return stand inside the loop?)"),
            (lambda found, truth: recall(found[-1:], truth[-1:]), "Only the last question counted. Every question has a recall, and the result is the average of all of them."),
            (average(lambda f, t: len(set(f[:10]) & set(t)) / 10), "k is not always 10. It is the length of a truth row: 3 in the first call, 2 in the third.")]


def test_recall_at_k():
    def check():
        import numpy as np
        import fieldbook as fb
        given, cases = [], recall_cases()
        for (found, truth), want in cases:
            r.trying(f"in the call recall_at_k({plain(found)}, {plain(truth)})")
            got = fb.recall_at_k(found, truth)
            if isinstance(got, bool) or not isinstance(got, (int, float, np.number)):
                return r.failed("recall_at_k", "Return one number between 0 and 1: the average over all questions.", "a number", type(got).__name__)
            given.append(float(got))
        bad = next((i for i, (_, want) in enumerate(cases) if not good_recall(given[i], want)), None)
        if bad is not None:
            why = next((text for slip, text in recall_slips() if all(r.close(got, slip(plain(found), plain(truth))) for got, ((found, truth), _) in zip(given, cases))),
                       "For each question: how many of its true ids are among the first k found, divided by k; then the average over the questions.")
            (found, truth), want = cases[bad]
            return r.failed("recall_at_k", f"In recall_at_k({plain(found)}, {plain(truth)}) the recall is not right. {why}", round(want, 3), round(given[bad], 3))
        r.passed("recall_at_k", "Recall: the share of the true neighbours an index found. The number every ANN index trades for speed.")
    r.task("recall_at_k", check)


def test_tune_ef():
    def check():
        import numpy as np
        import fieldbook as fb
        fb.recall_at_k([[1]], [[1]])          # smallest_ef measures with your recall_at_k
        vectors = fb.fake_embeddings(8000, seed=4)
        queries = fb.fake_embeddings(60, seed=8)
        choices, n = (16, 32, 64, 128, 256), len(queries)
        truth = fb.exact_neighbours(vectors, queries, 10)
        index = fb.hnsw_index(vectors, m=8, ef_construction=40)
        searches = []                         # (efSearch, number of questions) of every search that the function makes

        def hits(index, ef, truth):
            index.hnsw.efSearch = ef
            return np.array([len(set(f) & set(t)) for f, t in zip(index.search(queries[:len(truth)], 10)[1], truth)])

        def watch(index):
            """Notes every search on this index, with the effort that it had."""
            search = index.search

            def noted(x, k, *args, **kwargs):
                params = kwargs.get("params")
                searches.append((getattr(params, "efSearch", index.hnsw.efSearch), len(x)))
                return search(x, k, *args, **kwargs)
            vars(index)["search"] = noted

        def ask(index, truth, target, choices):
            searches.clear()
            index.hnsw.efSearch = 17          # none of the choices: if a search still has it, nobody set another value before
            r.trying(f"with target={target:.4g} and choices={choices}")
            return fb.smallest_ef(index, queries[:len(truth)], truth, k=10, target=target, choices=choices)

        found_by = {ef: hits(index, ef, truth) for ef in choices}

        def recall(ef, n=n):
            return float(found_by[ef][:n].sum() / (10 * n))
        # The first three targets lie between two possible recalls (steps of 1/600), so rounding errors cannot decide. The last one is missed by a hair: whoever rounds the recall
        # to whole percent takes it for reached. For this one, so many questions that there is such a recall.
        hair = [(recall(ef, some) + 1 / (20 * some), some) for some in range(n, 20, -1) for ef in choices if round(recall(ef, some) - 0.001, 2) >= recall(ef, some) + 1 / (20 * some)][:1]
        watch(index)
        went_on = False
        for target, some in [(0.9008, n), (0.9708, n), (0.9892, n)] + hair:
            want = next((ef for ef in choices if recall(ef, some) >= target), None)
            got = ask(index, truth[:some], target, choices)
            tried = [ef for ef, _ in searches]
            if got != want:
                shown = f"{target:.4g}"
                if not all(good_recall(fb.recall_at_k(f, t), value) for (f, t), value in recall_cases()):
                    return r.failed("tune_ef", "First get recall_at_k right. smallest_ef measures with it, so its answer cannot be right before.", want, got)
                if isinstance(got, (tuple, list)):
                    return r.failed("tune_ef", "Return the value of efSearch alone, without the recall: hnsw_bench.py prints what comes back.", want, got)
                if isinstance(got, float) and got <= 1:
                    return r.failed("tune_ef", "That is a recall. Return the value of efSearch that reaches it.", want, got)
                if tried and set(tried) == {17}:
                    return r.failed("tune_ef", "Your function does not change index.hnsw.efSearch, so every search has the same effort. Set it before each search.", want, f"{got}, with the same effort in every search")
                if tried and tried[0] == 17:
                    return r.failed("tune_ef", "The first search ran before you set index.hnsw.efSearch, so it still had the effort of the caller, and each recall belongs to the value before. Set the value "
                                    "first, then search.", want, got)
                if searches and max(asked for _, asked in searches) < some:
                    return r.failed("tune_ef", f"Your function searched for {max(asked for _, asked in searches)} of the {some} questions only. Give all of them to index.search at once: one question says little "
                                    "about the recall.", want, got)
                if got in choices and recall(got, some) < target:
                    return r.failed("tune_ef", f"efSearch {got} has a recall of {recall(got, some):.4f}, and the target is {shown}: " + ("missed by a hair, and missed all the same. Compare the recall as it is, "
                                    "not rounded and without a tolerance." if target <= recall(got, some) + 0.01 else "that is not enough. Return the first choice whose recall is at least the target."), want, got)
                if got in choices and recall(got, some) >= target:
                    if want in tried and tried.index(want) < len(tried) - 1 and tried == sorted(tried):
                        return r.failed("tune_ef", f"Your function measured efSearch {want}, whose recall of {recall(want, some):.3f} reaches the target {shown}, and did not take it. Compare with target, the input "
                                        "of the function, and return at once: the first value that is good enough is the answer.", want, got)
                    return r.failed("tune_ef", f"efSearch {got} does reach a recall of {shown}, but a smaller value already does. Try the choices from "
                                    "small to large and return at the first one that is good enough.", want, got)
                if got is None:
                    return r.failed("tune_ef", f"Your function found no choice that reaches a recall of {shown}, but efSearch {want} does. index.search returns two arrays, first the scores and "
                                    "then the ids. Is the recall measured with the ids, recall_at_k(found, truth)? And does the return None stand after the loop? Inside the loop it gives up at the first choice. "
                                    "(A function that ends without a return gives None, too.)", want, "None: no choice is good enough")
                return r.failed("tune_ef", f"For a target recall of {shown} the answer is not right. For each choice: set index.hnsw.efSearch, search the "
                                "queries, measure the recall of the ids found, and return the first choice that reaches the target.", want, got)
            went_on |= want is not None and any(ef > want for ef in tried)
        # A target that is reached exactly, and other choices: 512 is more than there are vectors, so that search misses nothing.
        few, some = vectors[:400], (24, 48, 96, 192, 512)
        truth = fb.exact_neighbours(few, queries, 10)
        index = fb.hnsw_index(few, m=16, ef_construction=40)
        want = next((ef for ef in some if hits(index, ef, truth).sum() >= 10 * n), some[-1])
        index.hnsw.efSearch = want
        exact = fb.recall_at_k(index.search(queries, 10)[1], truth) >= 1          # not when it adds up tenths: ten times 0.1 is 0.9999999999999999
        got = ask(index, truth, 1.0, some)
        if got != want and (exact or got is not None):
            if got is None:
                return r.failed("tune_ef", f"With target=1.0 your function returned None, but efSearch {want} finds every true neighbour: its recall is exactly 1.0. "
                                "\"At least the target\" includes the target itself: >= and not >.", want, "None: no choice is good enough")
            if got not in some:
                return r.failed("tune_ef", f"{got} is not one of the choices in this call, {some}. Go through choices, not through numbers of your own.", want, got)
            return r.failed("tune_ef", f"With target=1.0 and choices={some} the answer is the first value whose recall is 1.0.", want, got)
        r.trying("with target=1.01, which no choice can reach")
        try:
            last = fb.smallest_ef(index, queries, truth, k=10, target=1.01, choices=choices)
        except Exception as e:  # noqa: BLE001
            return r.failed("tune_ef", f"No choice can reach a recall of 1.01, and your function stopped with {type(e).__name__}: {e}. The caller asked for a number, and None says that there is none.", "None", type(e).__name__)
        if last is not None:
            return r.failed("tune_ef", "When no choice reaches the target, return None.", "None", repr(last))
        r.passed("tune_ef", "Tuning by measurement: the smallest efSearch that meets your recall target is the fastest good-enough search."
                 + (" One thing to save time: your function still measures the larger values when it has the answer already. A return in the loop ends it there." if went_on else ""))
    r.task("tune_ef", check)
