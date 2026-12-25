import pairs
import r


def shown(a):
    """An array as a person reads it: 0.548 and not 0.5479999780654907, which is what a rounded float32 number turns into."""
    import numpy as np
    return np.round(np.asarray(a, dtype=np.float64), 3).tolist()


def test_normalize():
    def check():
        import numpy as np
        import fieldbook as fb
        r.trying("in the call normalize([3, 4]), with a single vector")
        one = fb.normalize([3, 4])
        if one is None:
            return r.failed("normalize", "normalize returned None. End the function with a return of the scaled array.")
        if not isinstance(one, np.ndarray):
            return r.failed("normalize", "Return a NumPy array, for a list as well as for a matrix. np.asarray(m, dtype=np.float32) makes one.", "a float32 array", type(one).__name__)
        flat = one.reshape(-1)
        if one.shape != (2,) or not np.allclose(one, [0.6, 0.8]):
            slips = {(3 / 7, 4 / 7): "You divided by the sum of the numbers, 3 + 4 = 7, as in the example with the beats. The length of a vector is something else: np.linalg.norm takes the same axis and keepdims.",
                     (0.75, 1.0): "You divided by the largest number. A vector has length 1 when it is divided by its length: np.linalg.norm.",
                     (3 / 25, 4 / 25): "You divided by 3*3 + 4*4 = 25. The length is the square root of that, 5.",
                     (0.6, 0.8): f"The numbers are right, and the shape is not: {one.shape} in place of (2,). A single vector goes in, and a single vector comes out, not a matrix with one row."}
            why = next((text for numbers, text in slips.items() if flat.shape == (2,) and np.allclose(flat, numbers)), "")
            return r.failed("normalize", ("A single vector [3, 4] has length 5, so it becomes [0.6, 0.8]. " + why).strip(), [0.6, 0.8], shown(one))
        m = np.array([[3, 4], [1, 0], [0, 2]], dtype=np.float32)
        r.trying("with a matrix of 3 rows and 2 columns")
        try:
            got = fb.normalize(m)
        except ValueError as e:
            return r.failed("normalize", f"With a matrix of 3 rows NumPy stopped: {str(e).strip()}. The lengths must stand in a column next to "
                            "the rows: keepdims=True keeps them there.")
        if np.allclose(got, m / np.linalg.norm(m)):
            return r.failed("normalize", "Every row needs its own length: pass axis=-1 and keepdims=True to np.linalg.norm, "
                            "or the whole matrix is divided by one number.", [[0.6, 0.8], [1, 0], [0, 1]], shown(got))
        if np.allclose(got, m / np.linalg.norm(m, axis=0, keepdims=True)):
            return r.failed("normalize", "Here every column was divided by the length of the column (axis=0). The vectors are the rows: axis=-1 goes "
                            "along each row and gives one length for each.", [[0.6, 0.8], [1, 0], [0, 1]], shown(got))
        if not np.allclose(got, [[0.6, 0.8], [1, 0], [0, 1]], atol=1e-5):
            return r.failed("normalize", "Every row must be divided by its own length: these three rows have the lengths 5, 1 and 2.",
                            [[0.6, 0.8], [1, 0], [0, 1]], shown(got))
        # Thirds and sevenths, and numbers below zero: 0.6 and 0.8 hide it when somebody rounds, or loses a sign.
        r.trying("with a matrix of 2 rows and 3 columns")
        m = np.array([[1, -2, 2], [-6, 3, -2]], dtype=np.float32)
        want, got_too = np.array([[1, -2, 2], [-6, 3, -2]]) / [[3], [7]], fb.normalize(m.copy())
        if getattr(got_too, "shape", None) != want.shape or not np.allclose(got_too, want, atol=1e-5):
            same = getattr(got_too, "shape", None) == want.shape
            why = ("The numbers are right without their signs. A number below zero stays below zero: only the length changes." if same and np.allclose(got_too, np.abs(want), atol=1e-5) else
                   "The numbers are rounded. Leave them as they are: with 384 small numbers in a vector, every lost decimal changes the scores." if same and np.allclose(got_too, want, atol=0.06) else
                   "Every row must be divided by its own length: these two rows have the lengths 3 and 7.")
            return r.failed("normalize", why, shown(want), shown(got_too))
        if got.dtype == np.float32 and getattr(one, "dtype", None) != np.float32:      # the matrix was float32 already, the list was not
            return r.failed("normalize", "For the plain list [3, 4] the result is not float32. Turn m into an array first (np.asarray(m, dtype=np.float32)), "
                            "and take the lengths of this array, not of the list: one float64 in a division makes the whole result float64.",
                            "float32", getattr(one, "dtype", type(one).__name__))
        if got.dtype != np.float32 or getattr(one, "dtype", None) != np.float32:
            return r.failed("normalize", "Return float32 numbers, for a list as well as for a matrix: np.asarray(m, dtype=np.float32) "
                            "turns both into such an array.", "float32", got.dtype if got.dtype != np.float32 else getattr(one, "dtype", type(one).__name__))
        r.passed("normalize", "Length-1 vectors: now a dot product is the cosine, and a whole matrix can be scored in one product.")
    r.task("normalize", check)


def test_top_k():
    def check():
        import numpy as np
        import fieldbook as fb
        rng = np.random.default_rng(3)
        m = rng.standard_normal((2000, 32)).astype(np.float32)
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        q = m[17] * 0.9 + m[400] * 0.1
        q /= np.linalg.norm(q)
        scores = m @ q
        want = [int(i) for i in np.argsort(-scores)[:5]]
        r.trying("with a matrix of 2,000 rows and k=5")
        got = fb.top_k(q, m, k=5)
        wrong = pairs.not_pairs("top_k", got)
        if wrong and "row" in wrong[0] and "plain" not in wrong[0] or not isinstance(got, list):
            return r.failed("top_k", *wrong)
        if len(got) != 5:
            return r.failed("top_k", "With k=5 there must be 5 pairs. How many come back is the caller's choice: the input k.", 5, len(got))
        rows = [row for row, _ in got]
        if rows != want:
            if sorted(rows) == sorted(want):
                return r.failed("top_k", "The right rows, not sorted: argpartition finds the best k but leaves them in any "
                                "order. Sort those k by score, best first.", want, rows)
            if rows == [int(i) for i in np.argsort(scores)[:5]]:
                return r.failed("top_k", "Those are the 5 worst rows: partition the negative scores (-scores) so the highest come first.", want, rows)
            if sorted(rows) == [0, 1, 2, 3, 4]:
                return r.failed("top_k", "Your rows are only the numbers 0 to 4. Either only the first 5 rows of the matrix were looked at, or these are places and not rows: np.argsort of the k best scores "
                                "gives places among those k. Use them to pick from the k best rows, as lowest[...] does in the example with the cards.", want, rows)
            if rows == [int(i) for i in np.argsort(-np.abs(scores))[:5]]:
                return r.failed("top_k", "Some of these rows have a score far below zero, so they are the least like the query. Look for the highest scores, with their signs.", want, rows)
            return r.failed("top_k", "Score every row with matrix @ query and take the highest.", want, rows)
        if wrong:
            return r.failed("top_k", *wrong)
        if all(r.close(s, -scores[row]) for row, s in got):
            return r.failed("top_k", "The right rows, but the scores have the wrong sign. The minus is only for the search: give back the row's own score.",
                            [round(float(scores[row]), 4) for row in want], [round(s, 4) for _, s in got])
        if not all(r.close(s, scores[row]) for row, s in got):
            given = [s for _, s in got]
            why = ("These scores are rounded. Give back the whole number: search.py rounds when it prints." if all(r.close(s, scores[row], 0.051) for row, s in got) else
                   "This is 1 minus the score. The score itself is the cosine: higher means more alike." if all(r.close(s, 1 - scores[row]) for row, s in got) else
                   "These are the scores of the rows 0 to 4. A place among the k best is not a row: take the score at the row's own number." if all(r.close(s, scores[i]) for i, s in enumerate(given)) else
                   "Each pair is (row, that row's score).")
            return r.failed("top_k", why, [round(float(scores[row]), 4) for row in want], [round(s, 4) for s in given])
        r.trying("with a matrix of 2,000 rows and k=300")
        many = [row for row, _ in fb.top_k(q, m, k=300)]          # argpartition often returns a few rows in order by luck, never 300
        if many != [int(i) for i in np.argsort(-scores)[:300]]:
            return r.failed("top_k", "With k=300 the pairs are not in order, best first. argpartition only gathers the k best; sort those k by "
                            "their scores afterwards. (With a small k they often come out in order by luck.)" if sorted(many) == sorted(int(i) for i in np.argsort(-scores)[:300])
                            else "With k=300 those are not the 300 rows with the highest scores.",
                            [int(i) for i in np.argsort(-scores)[:5]], many[:5])
        r.trying("with a matrix of 3 rows and k=10")
        try:
            few = fb.top_k(q, m[:3], k=10)
        except ValueError as e:
            return r.failed("top_k", f"A matrix with 3 rows and k=10 stopped with: {e}. " + ("k is no larger than the number of rows now, and the last of 3 places is still 2, because counting starts at 0. The number "
                            "for argpartition is k - 1." if "kth(=3)" in str(e) else "When k is larger than the number of rows, return every row: make k no larger than the number of scores first."))
        if len(few) != 3:
            return r.failed("top_k", "When k is larger than the number of rows, return every row.", 3, len(few))
        order = [int(i) for i in np.argsort(-scores[:3])]
        if [row for row, _ in few] != order:
            return r.failed("top_k", "With 3 rows and k=10 all three come back, and not best first. The pairs are in order for every k.", order, [row for row, _ in few])
        r.trying("with a matrix of 3 rows and k=3")
        try:
            all_three = fb.top_k(q, m[:3], k=3)
        except ValueError as e:
            return r.failed("top_k", f"A matrix with 3 rows and k=3 stopped with: {e}. As many rows as k is no special case, but the last place is k - 1: counting starts at 0.")
        if [row for row, _ in all_three] != order:
            return r.failed("top_k", "With 3 rows and k=3 all three come back, best first.", order, [row for row, _ in all_three])
        r.passed("top_k", "Exact nearest neighbours: one matrix product and a partial sort. Every vector database is measured against this answer.")
    r.task("top_k", check)
