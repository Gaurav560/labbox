import r


def test_recall_at_k():
    def check():
        import numpy as np
        import fieldbook as fb
        cases = [(([[1, 2, 3]], [[1, 2, 4]]), 2 / 3), (([[1, 2, 3], [7, 8, 9]], [[1, 2, 3], [0, 0, 9]]), (1 + 1 / 3) / 2),
                 ((np.array([[5, 6, 1, 2]]), np.array([[1, 2]])), 0.0), ((np.array([[3, 2, 1]]), np.array([[1, 2, 3]])), 1.0)]
        for (found, truth), want in cases:
            r.trying(f"in the call recall_at_k({found if isinstance(found, list) else found.tolist()}, {truth if isinstance(truth, list) else truth.tolist()})")
            got = fb.recall_at_k(found, truth)
            if not isinstance(got, (int, float, np.floating)):
                return r.failed("recall_at_k", "Return one number between 0 and 1: the average over all questions.", "a number", type(got).__name__)
            if not r.close(got, want):
                if r.close(want, 0.0):
                    return r.failed("recall_at_k", "Only the first k found ids count (k is the length of a truth row): [5, 6, 1, 2] "
                                    "against the truth [1, 2] has recall 0, because 1 and 2 came too late.", want, round(got, 3))
                return r.failed("recall_at_k", "The recall is not right for recall_at_k(" + str(found if isinstance(found, list) else found.tolist()) +
                                ", " + str(truth if isinstance(truth, list) else truth.tolist()) + "). For each question: how many of its true ids are among "
                                "the first k found, divided by k; then the average over the questions.", round(want, 3), round(float(got), 3))
        r.passed("recall_at_k", "Recall: the share of the true neighbours an index found. The number every ANN index trades for speed.")
    r.task("recall_at_k", check)


def test_tune_ef():
    def check():
        import fieldbook as fb
        fb.recall_at_k([[1]], [[1]])          # smallest_ef measures with your recall_at_k
        vectors = fb.fake_embeddings(8000, seed=4)
        queries = fb.fake_embeddings(60, seed=8)
        truth = fb.exact_neighbours(vectors, queries, 10)
        index = fb.hnsw_index(vectors, m=8, ef_construction=40)

        def recall_with(ef):
            index.hnsw.efSearch = ef
            _, found = index.search(queries, 10)
            return sum(len(set(f) & set(t)) / 10 for f, t in zip(found, truth)) / len(truth)

        choices = (16, 32, 64, 128, 256)
        targets = [0.9008, 0.9708, 0.9892]          # between two possible recalls (steps of 1/600), so rounding cannot decide
        for target in targets:
            want = next((ef for ef in choices if recall_with(ef) >= target), None)
            index.hnsw.efSearch = 17          # none of the choices: if it is still there after the call, it was never set
            r.trying(f"with target={target} and choices={choices}")
            got = fb.smallest_ef(index, queries, truth, k=10, target=target, choices=choices)
            never_set = index.hnsw.efSearch == 17
            if got != want:
                if got in choices and recall_with(got) >= target:
                    return r.failed("tune_ef", f"efSearch {got} does reach a recall of {target}, but a smaller value already does. Try the choices from "
                                    "small to large and return at the first one that is good enough.", want, got)
                if never_set:
                    return r.failed("tune_ef", "Your function does not change index.hnsw.efSearch, so every search has the same effort. Set it before each search.", want, f"{got}, with the same effort in every search")
                if got is None:
                    return r.failed("tune_ef", f"Your function found no choice that reaches a recall of {target}, but efSearch {want} does. index.search returns two arrays, first the scores and "
                                    "then the ids. Is the recall measured with the ids? (A function that ends without a return gives None, too.)", want, "None: no choice is good enough")
                return r.failed("tune_ef", f"For a target recall of {target} the answer is not right. For each choice: set index.hnsw.efSearch, search the "
                                "queries, measure the recall of the ids found, and return the first choice that reaches the target.", want, got)
        r.trying("with target=1.01, which no choice can reach")
        if fb.smallest_ef(index, queries, truth, k=10, target=1.01, choices=choices) is not None:
            return r.failed("tune_ef", "When no choice reaches the target, return None.")
        r.passed("tune_ef", "Tuning by measurement: the smallest efSearch that meets your recall target is the fastest good-enough search.")
    r.task("tune_ef", check)
