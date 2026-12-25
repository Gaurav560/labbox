import r
from pairs import as_good, not_pairs, watched


def data():
    import fieldbook as fb
    vectors = fb.fake_embeddings(5000, seed=5)
    centroids = fb.train_centroids(vectors, 50)
    return fb, vectors, centroids


def why_not(got, table):
    """What the lists hold in place of the right rows. table: every vector's score against every centroid."""
    import numpy as np
    nearest, farthest = np.argmax(table, axis=1), np.argmin(table, axis=1)

    def same(lists):
        return all(sorted(map(int, a)) == sorted(map(int, b)) for a, b in zip(got, lists))
    right = [np.flatnonzero(nearest == c) for c in range(len(got))]
    if same([np.flatnonzero(farthest == c) for c in range(len(got))]):
        return "Your lists hold the vectors that lie farthest from each centroid. The nearest centroid is the one with the highest dot product."
    if any(np.asarray(x).dtype.kind == "f" and not np.array_equal(x, np.round(x)) for x in got):
        return "Your lists hold scores. They should hold the places in the matrix where the vectors of this centroid stand: their row numbers."
    if all(set(map(int, x)) <= {c} for c, x in enumerate(got)):
        return "Every list repeats one number, the centroid's. It should hold the places in the matrix where the vectors of this centroid stand: their row numbers."
    if same([x + 1 for x in right]):
        return "Every row number is one too high. Rows are counted from 0."
    if sorted(sorted(map(int, x)) for x in got) == sorted(x.tolist() for x in right):
        return "The right lists, in another order. The search counts on list c belonging to centroid c, so keep the order of the centroids."
    c = next(c for c, x in enumerate(got) if sorted(map(int, x)) != right[c].tolist())
    return f"List {c} should hold the rows whose nearest centroid is {c} (the highest dot product, np.argmax along each row)."


def test_build_lists():
    def check():
        import numpy as np
        fb, vectors, centroids = data()
        try:
            got = fb.build_lists(vectors, centroids)
        except ValueError as e:
            if "matmul" in str(e) or "shapes" in str(e):
                return r.failed("build_lists", f"The two matrices do not fit together: ValueError: {str(e)[:160]}. A row of vectors has 384 numbers, so it has to meet columns of 384 numbers. "
                                "The lesson turns the centroid matrix on its side for that.")
            raise
        if not isinstance(got, list) or len(got) != len(centroids):
            return r.failed("build_lists", "Return a list with one array per centroid, in centroid order."
                            + (" Is the return inside the loop? It has to stand after it." if isinstance(got, list) and len(got) == 1 else ""), len(centroids),
                            len(got) if isinstance(got, list) else type(got).__name__)
        if any(isinstance(x, tuple) for x in got):
            return r.failed("build_lists", "Each of your lists is a tuple with an array in it: np.where gives one array for each direction of a table. Take the first one, [0], or use np.flatnonzero.",
                            "an array of row numbers", "a tuple")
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
        table = vectors @ centroids.T
        nearest = np.argmax(table, axis=1)
        if any(sorted(int(i) for i in rows) != np.flatnonzero(nearest == c).tolist() for c, rows in enumerate(got)):
            return r.failed("build_lists", why_not(got, table))
        if not all(isinstance(x, np.ndarray) for x in got):
            return r.failed("build_lists", "The rows are right. Now make every list a NumPy array of whole numbers, np.array(rows, dtype=int): the search joins the lists with NumPy and uses "
                            "them as row numbers.", "NumPy arrays", type(next(x for x in got if not isinstance(x, np.ndarray))).__name__)
        r.trying("with the four small vectors of the lesson, where the third centroid gets no vectors")
        small = fb.build_lists(np.array([[1, 0], [0, 1], [0.8, 0.6], [0.6, 0.8]], dtype=np.float32), np.array([[1, 0], [0, 1], [-1, 0]], dtype=np.float32))
        rows = [[int(i) for i in x] for x in small]
        if [sorted(x) for x in rows] != [[0, 2], [1, 3], []]:           # the order inside a list does not matter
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
        scores = vectors @ q
        closest = [int(c) for c in np.argsort(-(centroids @ q))]

        def best(rows, k):
            return [int(i) for i in sorted(rows, key=lambda i: -scores[i])[:k]]

        def same(rows, want):
            return as_good(rows, want, scores)

        def opened(n):
            return np.concatenate([lists[c] for c in closest[:n]])
        # everything probed: must equal brute force
        r.trying(f"with every list opened (nprobe={len(centroids)}, and there are {len(centroids)} lists)")
        try:
            got = fb.ivf_search(q, vectors, centroids, lists, k=5, nprobe=len(centroids))
        except TypeError as e:
            if "integer scalar arrays" in str(e) or "list indices must be" in str(e):
                return r.failed("ivf_search", f"Your function stopped with TypeError: {e}. lists is an ordinary Python list, and that takes one number at a time, not an array of numbers. "
                                "Take the lists one after the other, then join them with np.concatenate.")
            raise
        if not_pairs("ivf_search", got):
            return r.failed("ivf_search", *not_pairs("ivf_search", got))
        want = best(range(len(vectors)), 5)
        rows = [row for row, _ in got]
        if not same(rows, want):
            order = opened(len(centroids))
            per_list = [i for c in closest for i in best(lists[c], 5)]
            fixed = next((n for n in range(1, len(centroids)) if same(rows, best(opened(n), 5))), None)
            if same([int(order[i]) for i in rows if i < len(order)], want):
                return r.failed("ivf_search", "Those are positions among the candidates, not rows of the full matrix. The score at position i belongs "
                                "to row candidates[i].", want, rows)
            if same(rows, per_list[:5]) and len(fb.ivf_search(q, vectors, centroids, lists, k=300, nprobe=len(centroids))) > len(lists[closest[0]]):
                return r.failed("ivf_search", "You took the best of the first list, then the best of the next one, and cut that to k. Put the candidates of all the opened lists together first, "
                                "then take the k best of them all.", want, rows)
            if fixed:
                return r.failed("ivf_search", f"This is the answer from {fixed} open list{'s' if fixed > 1 else ''}, and nprobe says {len(centroids)}. Open as many lists as nprobe says.", want, rows)
            if len(rows) != 5:
                return r.failed("ivf_search", f"For k=5 you returned {len(rows)} pairs, and the opened lists hold {len(vectors)} rows. Return the k best.", 5, len(rows))
            if same(rows, best(range(len(vectors)), None)[::-1][:5]):
                return r.failed("ivf_search", "Your list starts with the lowest scores. The highest score is the closest: it comes first.", want, rows)
            if not all(r.close(s, scores[row]) for row, s in got):
                return r.failed("ivf_search", "Each pair is (row, that row's score): the dot product of that row of vectors with the query.", [round(float(scores[row]), 4) for row, _ in got], [round(s, 4) for _, s in got])
            return r.failed("ivf_search", "With every list probed, IVF must give the brute-force answer: the k candidates with the highest scores, "
                            "best first, as rows of the full matrix.", want, rows)
        # one list probed: only that list's rows
        r.trying("with one open list (nprobe=1)")
        got = fb.ivf_search(q, vectors, centroids, lists, k=5, nprobe=1)
        if not_pairs("ivf_search", got):
            return r.failed("ivf_search", *not_pairs("ivf_search", got))
        from_lists = sorted({int(nearest[row]) for row, _ in got if 0 <= row < len(vectors)})
        if from_lists != closest[:1]:
            where = f"from list {from_lists[0]}" if len(from_lists) == 1 else f"from {len(from_lists)} lists"
            return r.failed("ivf_search", f"With nprobe=1, only the list of the centroid closest to the query is searched: list {closest[0]}, whose centroid has the highest dot product with it. Your rows come {where}.",
                            f"rows of list {closest[0]}", f"rows of the lists {from_lists[:6]}" if len(from_lists) > 1 else f"rows of list {from_lists[0] if from_lists else '(none)'}")
        ref = best(lists[closest[0]], 5)
        if not same([row for row, _ in got], ref):
            return r.failed("ivf_search", "The best k rows of the probed lists, best first.", ref, [row for row, _ in got])
        if not all(r.close(s, scores[row]) for row, s in got):
            return r.failed("ivf_search", "Each pair is (row, that row's score).", [round(float(scores[row]), 4) for row, _ in got], [round(s, 4) for _, s in got])
        r.trying(f"with k=300 and every list opened (nprobe={len(centroids)})")
        many = [row for row, _ in fb.ivf_search(q, vectors, centroids, lists, k=300, nprobe=len(centroids))]      # a few rows can be in order by luck, 300 cannot
        if not same(many, best(range(len(vectors)), 300)):
            return r.failed("ivf_search", "With k=300 the pairs are not in order, best first. If you use argpartition, sort the k best by their scores afterwards.",
                            want, many[:5])
        here = len(lists[closest[0]])
        r.trying(f"with k=300 and one open list (nprobe=1), which holds {here} rows")
        try:
            few = fb.ivf_search(q, vectors, centroids, lists, k=300, nprobe=1)
            short = [np.array([7, 2, 11])] + [np.array([], dtype=int)] * (len(centroids) - 1)
            r.trying("with lists that hold 3 rows in all and k=10, or no rows at all")
            three = fb.ivf_search(q, vectors, centroids, short, k=10, nprobe=len(centroids))
            none = fb.ivf_search(q, vectors, centroids, [np.array([], dtype=int)] * len(centroids), k=10, nprobe=3)
        except (ValueError, IndexError) as e:
            return r.failed("ivf_search", f"Lists with fewer than k rows stopped the search with {type(e).__name__}: {e}. Return the rows there are, best first, and "
                            "[] when there are none.")
        if len(few) > here:
            return r.failed("ivf_search", f"With nprobe=1 and k=300, the one open list holds {here} rows, and you returned {len(few)}. Return the rows there are: nprobe says how many lists to open, also when "
                            "they hold fewer than k rows.", here, len(few))
        if not same([row for row, _ in few], best(lists[closest[0]], 300)):
            return r.failed("ivf_search", f"With nprobe=1 and k=300, the one open list holds {here} rows. Return all of them, best first.", here, len(few))
        if isinstance(three, list) and len(three) == 10:
            return r.failed("ivf_search", "Your function does not use the lists that it is given. build_lists has filed the vectors already, and to file them again for every question "
                            "costs more than brute force.", "3 rows", "10 rows")
        if [row for row, _ in three or []] != best((7, 2, 11), 3) or none != []:
            return r.failed("ivf_search", "When the opened lists hold fewer than k rows, return all of them, best first; with no candidates return [].",
                            "3 rows, then []", f"{[row for row, _ in three or []]}, then {none}")
        r.trying("with one open list (nprobe=1)")
        matrix, seen = watched(vectors)
        fb.ivf_search(q, matrix, centroids, lists, k=5, nprobe=1)
        if sum(seen) >= len(vectors):
            return r.failed("ivf_search", "The answer is right, but every vector of the collection was scored. Score only the rows of the opened lists: "
                            "that is what makes the index fast.", f"{here} rows scored", f"{sum(seen)} rows scored")
        r.passed("ivf_search", "IVF: look only in the nearest lists. nprobe is the dial between speed and recall.")
    r.task("ivf_search", check)
