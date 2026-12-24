import r


def test_embed_texts():
    def check():
        import numpy as np
        import fieldbook as fb
        texts = ["A tiger crossed the path.", "Change the camera trap batteries every 21 days."]
        try:
            got = fb.embed(texts)
        except TypeError as e:
            if "generator" in str(e):          # np.array(model().embed(texts), dtype=np.float32)
                return r.failed("embed_texts", f"Your function stopped with TypeError: {e}. The model hands out its vectors one by one, and np.array needs them all at once. "
                                "Collect them in a list first.")
            raise
        if not isinstance(got, np.ndarray):
            return r.failed("embed_texts", "Return a NumPy array (np.array(...)), not a list or a generator.", "numpy.ndarray", type(got).__name__)
        if got.dtype == object:
            return r.failed("embed_texts", "np.array received the generator itself, not the vectors, so the array holds one object "
                            "and its shape is (). Collect the vectors in a list first.", (2, 384), got.shape)
        if got.shape != (2, 384):
            return r.failed("embed_texts", "One row of 384 numbers per text.", (2, 384), got.shape)
        if got.dtype != np.float32:
            return r.failed("embed_texts", "Use dtype float32: half the memory of float64, and what vector databases store.", "float32", got.dtype)
        direct = np.array(list(fb.model().embed(texts)), dtype=np.float32)
        if not np.allclose(got, direct, atol=1e-4):
            return r.failed("embed_texts", "The rows should be the model's vectors for the texts, in the same order.")
        r.trying("with a list that holds one text")
        if fb.embed(["only one"]).shape != (1, 384):
            return r.failed("embed_texts", "A list with one text gives a 1 x 384 matrix.", (1, 384), fb.embed(["only one"]).shape)
        r.passed("embed_texts", "Every text is now 384 numbers, made on your own CPU: no API, no cost, the same numbers every time.")
    r.task("embed_texts", check)


def cosine_slip(a, b, want, got):
    """The usual mistakes, each with the value it gives."""
    import numpy as np
    dot, la, lb = float(np.dot(a, b)), float(np.linalg.norm(a)), float(np.linalg.norm(b))
    for value, tip in [(dot, "That is the dot product alone. Divide it by the two lengths."),
                       (dot / la * lb, "Put the two lengths in brackets, dot / (length_a * length_b). Without brackets, Python divides by the first length and then multiplies by the second."),
                       (dot / la, "You divided by one length only. Divide by both."), (dot / lb, "You divided by one length only. Divide by both."),
                       (1 - want, "That is 1 minus the cosine, a distance. Return the cosine itself."),
                       (dot / (la + lb), "You divided by the sum of the two lengths. Divide by their product."),
                       (dot / (la * lb) ** 2, "A length is the square root of dot(a, a), and the square root is missing.")]:
        if r.close(got, value):
            return tip
    if any(got == round(want, places) for places in (1, 2, 3)):
        return "The value is rounded. Return it as it is: similar.py rounds only when it prints."
    return "Divide the dot product by the product of the two lengths."


def test_cosine():
    def check():
        import fieldbook as fb
        cases = [(([1, 0], [1, 0]), 1.0), (([1, 0], [0, 1]), 0.0), (([1, 0], [-1, 0]), -1.0), (([1, 1], [2, 2]), 1.0),
                 (([3, 4], [4, 3]), 0.96), (([1, 2, 2], [2, 0, 1]), 4 / (3 * 5 ** 0.5))]
        for (a, b), want in cases:
            r.trying(f"in the call cosine({a}, {b})")
            got = fb.cosine(a, b)
            if type(got) is not float:
                return r.failed("cosine", "Return an ordinary Python float. NumPy answers with its own kind of number, and float(...) "
                                "turns it into a Python one.", "float", type(got).__name__)
            if not r.close(got, want):
                return r.failed("cosine", f"cosine({a}, {b}) must be {round(want, 4)}, and your function gave {round(got, 4)}. " + cosine_slip(a, b, want, got), round(want, 4), round(got, 4))
        r.passed("cosine", "Cosine similarity: how alike two directions are, whatever the lengths. Every search by meaning in this course ranks by it.")
    r.task("cosine", check)
