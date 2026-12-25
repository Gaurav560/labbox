import r
from pairs import as_good, not_pairs, watched


def test_quantize_int8():
    def check():
        import numpy as np
        import fieldbook as fb
        m = np.array([[0.5, -0.2, 0.0], [-1.0, 0.1, 0.0], [0.25, 0.4, 0.0], [0.7, 0.3, 0.0]], dtype=np.float32)
        before = m.copy()
        r.trying("with a matrix of 4 rows and 3 columns, the last column all zeros")
        try:
            with np.errstate(all="ignore"):
                got = fb.quantize_int8(m)
        except ValueError as e:
            if "broadcast" in str(e):
                return r.failed("quantize_int8", "NumPy could not divide a matrix of 4 rows and 3 columns by your scales (" + str(e) + "). "
                                "There must be one scale per column, so take the largest value down the rows: axis=0.")
            raise
        if not isinstance(got, (tuple, list)) or len(got) != 2:
            return r.failed("quantize_int8", "Return a pair: (codes, scales).", "(codes, scales)", type(got).__name__)
        codes, scales = (np.asarray(x) for x in got)
        if codes.ndim == 1 and scales.ndim == 2:
            return r.failed("quantize_int8", "The pair is the wrong way round: return the codes first, then the scales.")
        if not np.array_equal(m, before):
            return r.failed("quantize_int8", "Your function changed the matrix it was given. Work out new arrays instead of changing m in place (m /= ... does that).")
        if codes.shape != m.shape:
            return r.failed("quantize_int8", "codes needs one number for every number of m, in the same shape.", m.shape, codes.shape)
        if codes.dtype != np.int8:
            return r.failed("quantize_int8", "Store the codes as np.int8: one byte each instead of four.", "int8", codes.dtype)
        if scales.size == len(m):
            return r.failed("quantize_int8", "You returned one scale for every row of m (4), and each column needs its own (3). Look down the columns for the largest value: axis=0.",
                            "3 scales", "4 scales")
        if scales.shape == m.shape:
            return r.failed("quantize_int8", "You returned a scale for every single number of m. One scale for each column is enough, and only then does the memory shrink.", "3 scales", f"{scales.size} scales")
        if scales.size != 3:
            return r.failed("quantize_int8", "Return one scale for each column: m has 3 columns here.", "3 scales", f"{scales.size} scale" + ("" if scales.size == 1 else "s"))
        if scales.shape not in ((3,), (1, 3)):          # (1, 3) is what keepdims=True gives: codes * scales works with both
            return r.failed("quantize_int8", "The scales have a shape that does not fit next to the codes. Return them as one row of 3 numbers.", "(3,)", scales.shape)
        if scales.dtype != np.float32:
            return r.failed("quantize_int8", f"The scales are {scales.dtype} numbers. Turn them into np.float32, as the lesson asks (astype does it): like the vectors, 4 bytes each.",
                            "float32", scales.dtype)
        scales = scales.reshape(3)
        if not np.isfinite(scales).all() or scales[2] == 0:
            return r.failed("quantize_int8", "A column of zeros has a largest value of 0: give it the scale 1, not 0 (0 divided by 0 gives NaN).", 1, scales[2])
        if not np.allclose(scales[:2], [1.0 / 127, 0.4 / 127], atol=1e-6):
            extra = (" The first column holds -1.0: its size counts, not its sign." if r.close(scales[0], 0.7 / 127, 1e-6) else
                     " Both columns got the same scale. Each one needs its own: take the largest value down the rows, axis=0." if r.close(scales[0], scales[1], 1e-9) else
                     " Yours is the largest value itself, so codes * scales would be 127 times too large." if np.allclose(scales[:2], [1.0, 0.4]) else
                     " Yours is turned round: 127 divided by the largest value." if np.allclose(scales[:2], [127, 317.5], rtol=1e-3) else "")
            return r.failed("quantize_int8", "A column's scale is its largest absolute value divided by 127." + extra, [round(1 / 127, 5), round(0.4 / 127, 5)],
                            [round(float(x), 5) for x in scales[:2]])
        if not r.close(scales[2], 1):
            return r.failed("quantize_int8", "A column of zeros gets the scale 1. A tiny number in its place does no harm to the zeros, but a new vector with 0.2 in this column, divided by it, "
                            "would give a code that is far too large for one byte.", 1, scales[2])
        if codes[:, 2].any():
            return r.failed("quantize_int8", "A column of zeros must give the code 0 everywhere.", [0, 0, 0, 0], codes[:, 2].tolist())
        exact = m[:, :2] / scales[:2]
        if np.abs(codes[:, :2] - exact).max() > 0.5 + 1e-3:             # an exact half may go either way
            row, column = (int(i) for i in np.unravel_index(np.abs(codes[:, :2] - exact).argmax(), exact.shape))
            value, code = float(exact[row, column]), int(codes[row, column])
            early = np.round(m.astype(np.int8)[:, :2] / scales[:2])
            cut = (" The numbers of m were made whole before they were divided, and 0.4 became 0. Divide first, then round, and change the type last." if np.array_equal(codes[:, :2], early) else
                   " It was cut, not rounded: round first, and only then change the type to np.int8." if code == int(value) else "")
            return r.failed("quantize_int8", f"{m[row, column]:g} divided by its scale is {value:.2f}, and the nearest whole number is {round(value)}." + cut,
                            round(value), code)
        r.trying("with 2,000 synthetic vectors of 384 numbers")
        v = fb.fake_embeddings(2000, seed=2)
        c, s = fb.quantize_int8(v)
        err = float(np.abs(fb.dequantize(c, s) - v).max())
        if err > 0.0015:
            return r.failed("quantize_int8", "Back from int8, every number of 2,000 synthetic vectors should be within about 0.001 of the original.", "at most 0.0015", round(err, 4))
        r.passed("quantize_int8", "A quarter of the memory, and the neighbours barely move: this is scalar quantization, and vector databases like Qdrant offer it as a setting.")
    r.task("quantize_int8", check)


def test_binary_rescore():
    def check():
        import numpy as np
        import fieldbook as fb
        vectors = fb.fake_embeddings(6000, seed=3)
        bits = fb.binary_codes(vectors)
        q = fb.fake_embeddings(1, seed=11)[0]
        distances = fb.hamming(fb.binary_codes(q)[0], bits)
        exact = vectors @ q
        order = np.argsort(distances, kind="stable")
        # A shortlist that is not longer than k comes back whole, so one row too many or too few shows. The row after it differs in more bits
        # and scores better than one of the shortlist: a shortlist that is one too long would let it in.
        whole = next(n for n in range(15, 400) if distances[order[n - 1]] < distances[order[n]] and exact[order[n]] > exact[order[:n]].min() + 1e-3)
        for k, candidates in ((5, 20), (5, 300), (300, 320), (whole, whole)):          # a few rows can be in order by luck, 300 cannot
            call = f"binary_search(q, codes, vectors, k={k}, candidates={candidates})"
            cutoff = np.sort(distances)[candidates - 1]
            r.trying(f"in the call {call} with {len(vectors)} rows")
            try:
                got = fb.binary_search(q, bits, vectors, k=k, candidates=candidates)
            except TypeError as e:
                if "bitwise_xor" in str(e):
                    return r.failed("binary_rescore", "Your function compared the numbers of the question with the bits of the rows, and NumPy stopped with a TypeError. The question comes as floats: "
                                    "make its bits first. binary_codes does that for one vector, too, and gives a matrix with one row.")
                raise
            if not_pairs("binary_search", got):
                return r.failed("binary_rescore", *not_pairs("binary_search", got))
            if len(got) != k:
                short = " Your shortlist is one row too short: it needs exactly as many rows as candidates says." if len(got) == k - 1 == candidates - 1 else \
                    " Is your shortlist as long as candidates says?" if len(got) < k else ""
                return r.failed("binary_rescore", f"{call} must return {k} (row, score) pairs.{short}", k, len(got))
            rows, scores = [row for row, _ in got], [score for _, score in got]
            if any(not 0 <= i < len(vectors) or distances[i] > cutoff for i in rows):
                if max(rows) < candidates:
                    return r.failed("binary_rescore", f"{call} returned places inside the shortlist, not rows of the collection. Look each place up in your "
                                    "shortlist to get the row.")
                longer = " Your shortlist is one row too long." if k == whole else ""
                far = [i for i in rows if not 0 <= i < len(vectors) or distances[i] > cutoff]
                return r.failed("binary_rescore", f"{call} returned rows that are not among the {candidates} with the fewest differing bits. Only the shortlist may "
                                f"be scored: the rows with the smallest Hamming distances.{longer}", f"at most {int(cutoff)} differing bits",
                                f"row {far[0]} with {int(distances[far[0]]) if 0 <= far[0] < len(vectors) else 'none: there is no such row'}")
            if any(abs(exact[i] - s) > 1e-4 for i, s in zip(rows, scores)):
                return r.failed("binary_rescore", "The scores are rounded. Give them back as they are: whoever prints them can round them." if all(abs(exact[i] - s) <= 0.051 for i, s in zip(rows, scores)) else
                                "Rescore with the full float vectors: each pair's score is the dot product of vectors[row] and the query.",
                                round(float(exact[rows[0]]), 4), round(scores[0], 4))
            if scores != sorted(scores, reverse=True):
                return r.failed("binary_rescore", f"{call} is not in order: sort the pairs by their exact scores, best first.")
            sure = np.sort(exact[distances < cutoff])[::-1][:k]          # rows that are on every correct shortlist
            if len(sure) == k and scores[-1] < sure[-1] - 1e-4:
                by_bytes = np.argsort((bits != fb.binary_codes(q)[0]).sum(axis=1), kind="stable")[:candidates]
                if r.close(scores[0], exact[by_bytes].max(), 1e-5) and set(rows) <= set(by_bytes.tolist()):
                    return r.failed("binary_rescore", "Your shortlist counts how many bytes differ. One byte holds 8 bits, and two bytes can differ in one of them or in all 8: hamming, right above, counts the single bits.",
                                    round(float(sure[-1]), 4), round(scores[-1], 4))
                return r.failed("binary_rescore", f"{call} left out a better row that is on the shortlist. Score all {candidates} rows of the shortlist, then keep the {k} best.",
                                round(float(sure[-1]), 4), round(scores[-1], 4))
        r.trying("")
        truth = [int(i) for i in np.argsort(-exact)[:5]]
        for candidates, what in ((len(vectors), "With every row on the shortlist"), (10 * len(vectors), "With candidates larger than the number of rows")):
            try:
                rows = [row for row, _ in fb.binary_search(q, bits, vectors, k=5, candidates=candidates)]
            except (ValueError, IndexError) as e:
                return r.failed("binary_rescore", f"{what} ({candidates} candidates, 6000 rows), your function stopped with {type(e).__name__}: {e}. "
                                "A shortlist cannot be longer than the collection, and places are counted from 0.")
            if not as_good(rows, truth, exact):
                return r.failed("binary_rescore", f"{what}, rescoring must give the exact brute-force answer.", truth, rows)
        matrix, seen = watched(vectors)
        fb.binary_search(q, bits, matrix, k=5, candidates=100)
        if sum(seen) >= len(vectors):
            return r.failed("binary_rescore", "The answer is right, but every full vector of the collection was scored. Score only the rows of the shortlist: that is why the "
                            "full vectors can stay on disk.", "100 rows scored", f"{sum(seen)} rows scored")
        r.passed("binary_rescore", "32 times less memory for the search, and nearly all of the accuracy back by rescoring a shortlist: this is binary quantization, as Qdrant and others offer it.")
    r.task("binary_rescore", check)
