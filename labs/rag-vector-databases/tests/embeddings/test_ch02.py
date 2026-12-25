import r


def rows_missing(shape, n):
    """What the shape of the result says about the slip, for n texts."""
    if shape == (384,) or (n > 1 and shape == (1, 384)):
        return "That is the vector of one text alone. Every text of the list needs its row." if n > 1 else \
            "That is a single row of numbers without the table around it: the shape has to say one row, 384 columns."
    if shape == (384, n):
        return "Rows and columns are swapped: a text is a row, not a column."
    if shape == (384 * n,):
        return "All the numbers stand in one long row. Keep a row for each text."
    return "One row of 384 numbers per text."


def test_embed_texts():
    def check():
        import numpy as np
        import fieldbook as fb
        from fastembed import TextEmbedding
        loads, load = [], TextEmbedding.__init__

        def counted(self, *args, **kwargs):
            loads.append(1)
            return load(self, *args, **kwargs)
        TextEmbedding.__init__ = counted
        texts = ["A tiger crossed the path.", "Change the camera trap batteries every 21 days."]
        try:
            got = fb.embed(texts)
        except TypeError as e:
            if "generator" in str(e):          # np.array(model().embed(texts), dtype=np.float32)
                return r.failed("embed_texts", f"Your function stopped with TypeError: {e}. The model hands out its vectors one by one, and np.array needs them all at once. "
                                "Collect them in a list first.")
            raise
        except AttributeError as e:
            if "_lru_cache_wrapper" in str(e):
                return r.failed("embed_texts", "model is a function. Its brackets are missing: model() gives you the loaded model, and that has the embed method.")
            raise
        if not isinstance(got, np.ndarray):
            return r.failed("embed_texts", "Return a NumPy array (np.array(...)), not a list or a generator.", "numpy.ndarray", type(got).__name__)
        if got.dtype == object:
            return r.failed("embed_texts", "np.array received the generator itself, not the vectors, so the array holds one object "
                            "and its shape is (). Collect the vectors in a list first.", (2, 384), got.shape)
        if got.shape != (2, 384):
            return r.failed("embed_texts", rows_missing(got.shape, 2), (2, 384), got.shape)
        if got.dtype != np.float32:
            return r.failed("embed_texts", "Use dtype float32: half the memory of float64, and what vector databases store.", "float32", got.dtype)
        if not got.any():
            return r.failed("embed_texts", "The matrix holds only zeros. The vectors that the model hands out never got into it.")
        direct = np.array(list(fb.model().embed(texts)), dtype=np.float32)
        if not np.allclose(got, direct, atol=1e-4):
            return r.failed("embed_texts", "The rows should be the model's vectors for the texts, in the same order.")
        r.trying("with a list that holds one text")
        one = fb.embed(["only one"])
        if not isinstance(one, np.ndarray) or one.shape != (1, 384):
            return r.failed("embed_texts", "A list with one text gives a 1 x 384 matrix. " + rows_missing(getattr(one, "shape", None), 1), (1, 384), getattr(one, "shape", type(one).__name__))
        r.trying("with a list in which one text stands twice")
        loads.clear()
        again = fb.embed(texts[::-1] + texts[1:])
        if not isinstance(again, np.ndarray) or again.shape != (3, 384):
            return r.failed("embed_texts", "Three texts need three rows, also when one of them stands in the list twice.", (3, 384), getattr(again, "shape", type(again).__name__))
        if not np.allclose(again, direct[[1, 0, 1]], atol=1e-4):
            return r.failed("embed_texts", "Row 0 has to be the vector of the first text, row 1 of the second, and so on, whatever the texts are. The order of your rows is another one.")
        if loads:
            return r.failed("embed_texts", "The vectors are right, but embed loads the model again at every call, and that costs about half a second each time. "
                            "model() gives you the one that is loaded already.")
        r.passed("embed_texts", "Every text is now 384 numbers, made on your own CPU: no API, no cost, the same numbers every time.")
    r.task("embed_texts", check)


CASES = [([1, 0], [1, 0]), ([1, 0], [0, 1]), ([1, 0], [-1, 0]), ([1, 1], [2, 2]), ([3, 4], [4, 3]), ([1, 2, 2], [2, 0, 1])]


def right(a, b):
    import numpy as np
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def cosine_slip(results):
    """The usual mistakes, each with what it gives: the sentence for the one that explains every result, or a general one."""
    import numpy as np

    def dot(a, b):
        return float(np.dot(a, b))

    def size(a):
        return float(np.linalg.norm(a))
    slips = [
        (lambda a, b: dot(a, b), "That is the dot product alone. Divide it by the two lengths."),
        (lambda a, b: dot(a, b) / size(a) * size(b), "Put the two lengths in brackets, dot / (length_a * length_b). Without brackets, Python divides by the first length and then multiplies by the second."),
        (lambda a, b: dot(a, b) / size(a), "You divided by one length only. Divide by both."),
        (lambda a, b: dot(a, b) / size(b), "You divided by one length only. Divide by both."),
        (lambda a, b: dot(a, b) / (len(a) * len(b)), "len(a) says how many numbers a vector has. The length of the arrow is something else: the square root of dot(a, a)."),
        (lambda a, b: 1 - right(a, b), "That is 1 minus the cosine, a distance. Return the cosine itself."),
        (lambda a, b: size(np.subtract(a, b)), "That is the distance between the two points. The cosine is the dot product, divided by the two lengths."),
        (lambda a, b: dot(a, b) / (size(a) + size(b)), "You divided by the sum of the two lengths. Divide by their product."),
        (lambda a, b: dot(a, b) / (size(a) * size(b)) ** 2, "A length is the square root of dot(a, a), and the square root is missing."),
        (lambda a, b: float(np.degrees(np.arccos(np.clip(right(a, b), -1, 1)))), "That is the angle. Return its cosine: the dot product, divided by the two lengths."),
        (lambda a, b: float(np.arccos(np.clip(right(a, b), -1, 1))), "That is the angle. Return its cosine: the dot product, divided by the two lengths."),
        (lambda a, b: abs(right(a, b)), "Two arrows that point in opposite directions have the cosine -1.0. Keep the minus sign."),
        (lambda a, b: right(a[:2], b[:2]), "Your function uses only the first two numbers of each vector. Go through all of them, however many there are."),
        (lambda a, b: a[0] * b[0] / (size(a) * size(b)), "Only the first pair of numbers was multiplied. Is the return inside the loop? It has to stand after it."),
        (lambda a, b: dot(a, b) // (size(a) * size(b)), "// cuts off everything after the decimal point. Use / here."),
    ]
    for value, sentence in slips:
        if all(r.close(got, value(a, b)) for (a, b), got in zip(CASES, results)):
            return sentence
    if all(any(got == round(right(a, b), places) for places in (1, 2, 3)) for (a, b), got in zip(CASES, results)):
        return "The value is rounded. Return it as it is: similar.py rounds only when it prints."
    return "Divide the dot product by the product of the two lengths."


def wrong_kind(got):
    """What to say when the result is no ordinary Python float, or None when it is one."""
    import numpy as np
    if type(got) is float:
        return None
    if isinstance(got, np.ndarray) and got.ndim:
        return ("That is a whole array of numbers, and the cosine is one number. a * b multiplies the pairs and stops there. "
                "np.dot(a, b) also adds them up.")
    if isinstance(got, str):
        return "Return the number itself, not a text. similar.py turns it into a text when it prints."
    if got is None:
        return "Return the cosine, an ordinary Python float."
    return ("Return an ordinary Python float. NumPy answers with its own kind of number, and float(...) "
            "turns it into a Python one, when it stands around the whole result.")


def test_cosine():
    def check():
        import numpy as np
        import fieldbook as fb
        results = []
        for a, b in CASES:
            r.trying(f"in the call cosine({a}, {b})")
            got = fb.cosine(a, b)
            if wrong_kind(got):
                return r.failed("cosine", wrong_kind(got), "float", type(got).__name__)
            results.append(got)
        for (a, b), got in zip(CASES, results):
            want = right(a, b)
            if not r.close(got, want):
                return r.failed("cosine", f"cosine({a}, {b}) must be {round(want, 4)}, and your function gave {round(got, 4)}. " + cosine_slip(results), round(want, 4), round(got, 4))
        rows = np.array([[0.6, 0.8, 0.0], [0.0, 0.8, 0.6]], dtype=np.float32)
        r.trying("with two rows of float32 numbers, the kind that embed gives")
        got = fb.cosine(rows[0], rows[1])
        if wrong_kind(got):
            return r.failed("cosine", "With lists your function gives a Python float, but not with two rows of embed: their numbers are NumPy's, and a sum of "
                            "them is NumPy's, too. float(...) around the whole result turns it into an ordinary one.", "float", type(got).__name__)
        if not r.close(got, 0.64):
            return r.failed("cosine", "With two rows of embed, whose numbers are float32, your function gives another value than with lists.", 0.64, round(got, 4))
        r.passed("cosine", "Cosine similarity: how alike two directions are, whatever the lengths. Every search by meaning in this course ranks by it.")
    r.task("cosine", check)
