import r


def data():
    import fieldbook as fb
    vectors = fb.fake_embeddings(5000, seed=5)
    centroids = fb.train_centroids(vectors, 50)
    return fb, vectors, centroids


def test_build_lists():
    def check():
        import numpy as np
        fb, vectors, centroids = data()
        got = fb.build_lists(vectors, centroids)
        nearest = np.argmax(vectors @ centroids.T, axis=1)
        if not isinstance(got, list) or len(got) != len(centroids):
            return r.failed("build_lists", "Return a list with one array per centroid, in centroid order.", len(centroids),
                            len(got) if isinstance(got, list) else type(got).__name__)
        if any(np.ndim(x) != 1 for x in got):
            return r.failed("build_lists", "Each list holds the row numbers of its vectors, not the vectors themselves.", "one row of numbers per list",
                            f"arrays with {max(np.ndim(x) for x in got)} dimensions")
        if any(np.asarray(x).dtype == bool for x in got):
            return r.failed("build_lists", "Your lists hold True or False for every vector. np.flatnonzero turns such a row into the places of the True ones, and these are the row numbers.",
                            "row numbers", "True and False")
        sizes = [len(x) for x in got]
        if sum(sizes) != len(vectors):
            return r.failed("build_lists", "Every vector belongs to exactly one list, so the lengths of the lists add up to the number of vectors. "
                            "Look for the highest score along each row (one row per vector), not down each column.", len(vectors), sum(sizes))
        for c, rows in enumerate(got):
            if sorted(int(i) for i in rows) != [int(i) for i in np.flatnonzero(nearest == c)]:
                return r.failed("build_lists", f"List {c} should hold the rows whose nearest centroid is {c} (the highest dot product, np.argmax along each row).")
        r.trying("with the four small vectors of the lesson, where the third centroid gets no vectors")
        small = fb.build_lists(np.array([[1, 0], [0, 1], [0.8, 0.6], [0.6, 0.8]], dtype=np.float32), np.array([[1, 0], [0, 1], [-1, 0]], dtype=np.float32))
        rows = [[int(i) for i in x] for x in small]
        if rows != [[0, 2], [1, 3], []]:
            return r.failed("build_lists", "A centroid without vectors still gets a list, an empty one: list c must belong to centroid c." if len(rows) != 3 else
                            "With the four small vectors of the lesson the lists are not right.", [[0, 2], [1, 3], []], rows)
        for c, x in enumerate(small):          # the search uses these numbers as rows, and NumPy takes only whole numbers there
            kind = np.asarray(x).dtype
            if kind.kind not in "iu":
                holds = f"decimal numbers ({kind})" if kind.kind == "f" else f"values of the type {kind}"
                empty = "is empty, and an empty list does not say what it holds, so NumPy takes it for" if len(x) == 0 else "holds"
                return r.failed("build_lists", f"The rows are right, but list {c} {empty} {holds}. The next task uses the lists as row numbers. There NumPy accepts whole "
                                "numbers only and stops with an IndexError. Say the type yourself, np.array(rows, dtype=int), or use np.flatnonzero, which always gives whole numbers.",
                                "whole numbers (int64)", holds)
        r.passed("build_lists", "The inverted lists: every vector filed under its nearest centroid, like books under a shelf label.")
    r.task("build_lists", check)


def test_ivf_search():
    def check():
        import numpy as np
        fb, vectors, centroids = data()
        nearest = np.argmax(vectors @ centroids.T, axis=1)
        lists = [np.flatnonzero(nearest == c) for c in range(len(centroids))]
        q = fb.fake_embeddings(1, seed=9)[0]
        # everything probed: must equal brute force
        r.trying(f"with every list opened (nprobe={len(centroids)}, and there are {len(centroids)} lists)")
        got = fb.ivf_search(q, vectors, centroids, lists, k=5, nprobe=len(centroids))
        scores = vectors @ q
        want = [int(i) for i in np.argsort(-scores)[:5]]
        if got is None:
            return r.failed("ivf_search", "ivf_search returned None. End the function with a return of the list of pairs.")
        rows = [row for row, _ in got]
        if rows != want:
            order = np.concatenate([lists[c] for c in np.argsort(-(centroids @ q))])
            if [int(i) for i in np.argsort(-scores[order])[:5]] == [int(i) for i in rows]:
                return r.failed("ivf_search", "Those are positions among the candidates, not rows of the full matrix. The score at position i belongs "
                                "to row candidates[i].", want, rows)
            return r.failed("ivf_search", "With every list probed, IVF must give the brute-force answer: the k candidates with the highest scores, "
                            "best first, as rows of the full matrix.", want, rows)
        # one list probed: only that list's rows
        best_list = int(np.argmax(centroids @ q))
        r.trying("with one open list (nprobe=1)")
        got = fb.ivf_search(q, vectors, centroids, lists, k=5, nprobe=1)
        if not set(row for row, _ in got) <= set(int(i) for i in lists[best_list]):
            return r.failed("ivf_search", "With nprobe=1, only the list of the centroid closest to the query is searched.")
        ref = sorted(((float(scores[i]), int(i)) for i in lists[best_list]), reverse=True)[:5]
        if [row for row, _ in got] != [i for _, i in ref]:
            return r.failed("ivf_search", "The best k rows of the probed lists, best first.", [i for _, i in ref], [row for row, _ in got])
        if not all(isinstance(row, int) and isinstance(s, float) for row, s in got):
            return r.failed("ivf_search", "Return plain Python ints and floats: int(...) for the row, float(...) for the score.")
        if not all(r.close(s, scores[row]) for row, s in got):
            return r.failed("ivf_search", "Each pair is (row, that row's score).", [round(float(scores[row]), 4) for row, _ in got], [round(s, 4) for _, s in got])
        r.trying(f"with k=300 and every list opened (nprobe={len(centroids)})")
        many = [row for row, _ in fb.ivf_search(q, vectors, centroids, lists, k=300, nprobe=len(centroids))]      # a few rows can be in order by luck, 300 cannot
        if many != [int(i) for i in np.argsort(-scores)[:300]]:
            return r.failed("ivf_search", "With k=300 the pairs are not in order, best first. If you use argpartition, sort the k best by their scores afterwards.",
                            [int(i) for i in np.argsort(-scores)[:5]], many[:5])
        short = [np.array([7, 2, 11])] + [np.array([], dtype=int)] * (len(centroids) - 1)
        r.trying("with lists that hold 3 rows in all and k=10, or no rows at all")
        try:
            few = fb.ivf_search(q, vectors, centroids, short, k=10, nprobe=len(centroids))
            none = fb.ivf_search(q, vectors, centroids, [np.array([], dtype=int)] * len(centroids), k=10, nprobe=3)
        except (ValueError, IndexError) as e:
            return r.failed("ivf_search", f"Lists with fewer than k rows stopped the search with {type(e).__name__}: {e}. Return the rows there are, best first, and "
                            "[] when there are none.")
        if [row for row, _ in few] != sorted((7, 2, 11), key=lambda i: -scores[i]) or none != []:
            return r.failed("ivf_search", "When the opened lists hold fewer than k rows, return all of them, best first; with no candidates return [].",
                            "3 rows, then []", f"{[row for row, _ in few]}, then {none}")
        seen = []

        class Watched(np.ndarray):
            def __matmul__(self, other):
                seen.append(self.shape[0] if self.ndim == 2 else 0)
                return np.asarray(self) @ np.asarray(other)
        r.trying("with one open list (nprobe=1)")
        fb.ivf_search(q, vectors.view(Watched), centroids, lists, k=5, nprobe=1)
        if seen and max(seen) == len(vectors):
            return r.failed("ivf_search", "The answer is right, but every vector of the collection was scored. Score only the rows of the opened lists: "
                            "that is what makes the index fast.", f"{len(lists[best_list])} rows scored", f"{max(seen)} rows scored")
        r.passed("ivf_search", "IVF: look only in the nearest lists. nprobe is the dial between speed and recall.")
    r.task("ivf_search", check)
