"""For the searches that give back (row, score) pairs, best first: what is wrong with the result, and which rows were scored."""
import r


def not_pairs(name, got):
    """What to say when the result is no list of pairs of ordinary numbers: (message, expected, actual), or None when it is one."""
    if got is None:
        return (f"{name} returned None. End the function with a return of the list of pairs.",)
    if not isinstance(got, list):
        return f"Return a list of (row, score) pairs. This is a {type(got).__name__}.", "a list", type(got).__name__
    if any(not hasattr(p, "__len__") or len(p) != 2 for p in got):
        return "Return pairs, (row, score): the row alone does not say how close it is.", "[(12, 0.71), ...]", str(got[:3])
    if any(getattr(getattr(row, "dtype", None), "kind", "") == "f" or isinstance(row, float) for row, _ in got):
        return "Each pair is (row, score): the row comes first, then its score.", "(12, 0.71)", str(tuple(got[0]))
    if not all(type(row) is int and type(s) is float for row, s in got):       # np.float64 calls itself a float, too
        return "Return plain Python ints and floats: int(...) for the row, float(...) for the score.", "int, float", ", ".join(type(x).__name__ for x in got[0])
    return None


def as_good(rows, want, scores):
    """The same rows in the same order; two rows with the same score may change places."""
    return len(rows) == len(want) and len(set(rows)) == len(rows) and all(0 <= a < len(scores) and r.close(scores[a], scores[b], 1e-5) for a, b in zip(rows, want))


def watched(vectors):
    """The same matrix, but it notes how many of its rows are multiplied with something: (matrix, list of numbers of rows)."""
    import numpy as np
    seen, width = [], vectors.shape[1]
    scoring = {np.dot, np.inner, np.vdot, np.einsum, np.tensordot}

    def note(things):
        rows = [x.size // width for x in things if isinstance(x, Watched)]
        if rows:
            seen.append(max(rows))

    def plain(x):
        return np.asarray(x) if isinstance(x, Watched) else type(x)(plain(y) for y in x) if type(x) in (list, tuple) else x

    class Watched(np.ndarray):
        def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
            if ufunc is np.multiply or "mat" in ufunc.__name__ or "vec" in ufunc.__name__:
                note(inputs)
            return getattr(ufunc, method)(*map(plain, inputs), **{k: plain(v) for k, v in kwargs.items()})

        def __array_function__(self, func, types, args, kwargs):
            if func in scoring:
                note(args)
            return func(*map(plain, args), **{k: plain(v) for k, v in kwargs.items()})

        def dot(self, other, out=None):
            note([self])
            return np.asarray(self).dot(np.asarray(other))
    return vectors.view(Watched), seen
