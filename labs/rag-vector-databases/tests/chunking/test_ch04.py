import r

TEN = " ".join(str(i) for i in range(1, 11))
CASES = [(("a b c d e f g", 3, 1), ["a b c", "c d e", "e f g"]),
         ((TEN, 4, 0), ["1 2 3 4", "5 6 7 8", "9 10"]),
         ((TEN, 4, 2), ["1 2 3 4", "3 4 5 6", "5 6 7 8", "7 8 9 10"]),
         (("a b c d", 10, 2), ["a b c d"]),
         (("a b", 10, 2), ["a b"]),
         (("one  two\nthree four five", 2, 0), ["one two", "three four", "five"])]


def windows(words, size, step, stop=True):
    """What right code gives: a window every `step` words, until one reaches the last word."""
    out = []
    for start in range(0, len(words), step):
        out.append(" ".join(words[start:start + size]))
        if stop and start + size >= len(words):
            break
    return out


# What the usual slips give, each with the sentence that names it.
SLIPS = [
    (lambda t, s, o: windows(t.split(), s, s - o)[:1], "Your function gives back the first window only. Is the return inside the loop? It has to stand after the loop, as far to the left as the for."),
    (lambda t, s, o: windows(t.split(), s, s), "Your windows follow each other without repeating anything. The next one starts overlap words earlier: size - overlap words after the start of the one before."),
    (lambda t, s, o: windows(t.split(), s, o) if o else None, "The next window starts size - overlap words after the start of the one before. Yours starts only overlap words later."),
    (lambda t, s, o: windows(t.split(), s, s + o), "Words between two windows are lost, because the next one starts too late. It starts size - overlap words after the start of the one before."),
    (lambda t, s, o: windows(list(t), s, s - o) if t else None, "size counts words, and your function counts letters. Cut the text into words first: text.split()."),
    (lambda t, s, o: ["".join(t[i:i + s]) for i in range(0, len(t), s - o)], "size counts words, and your function counts letters. Cut the text into words first: text.split()."),
    (lambda t, s, o: ["".join(t[i:i + s]) for i in range(0, len(t), s - o) if i == 0 or i + o < len(t)], "size counts words, and your function counts letters. Cut the text into words first: text.split()."),
    (lambda t, s, o: [w.replace(" ", "") for w in windows(t.split(), s, s - o)], "The words of a window stand without spaces between them. Join them with one space: \" \"."),
    (lambda t, s, o: [" ".join(w.split()[:s - 1]) for w in windows(t.split(), s, s - o)], "Every window is one word too short. A slice stops before its end, so words[start:start + size] already has size words."),
    (lambda t, s, o: windows(t.split(" "), s, s - o), "This text has a line break and a double space in it, and split(\" \") cuts only at single spaces. split() without an argument cuts at any run of spaces and line breaks."),
    (lambda t, s, o: [" ".join(t.split()[i:i + s]) for i in range(0, len(t.split()) - o, s - o)],
     "A text with no more words than the overlap gets no window at all, so it is lost. A short text is always one window."),
    (lambda t, s, o: windows(t.split(), s, s - o)[:-1] + [" ".join(t.split()[-s:])], "The last window starts in its turn, like all the others, and may be shorter. Yours was filled up from the back."),
]


def what_is_wrong(done):
    """One sentence for the first case that differs: the slip that explains every result, or what this case shows."""
    n, got = next((n, got) for n, got in enumerate(done) if got != CASES[n][1])
    (text, size, overlap), want = CASES[n]
    for give, sentence in SLIPS:
        if all(give(*case) == result for (case, _), result in zip(CASES, done)):
            return n, sentence
    if len(text.split()) <= size and not got:
        return n, f"A text with fewer words than size is one window. For size={size}, overlap={overlap} your list is empty."
    if got == want[:len(got)]:
        return n, (f"The end of the text is missing for size={size}, overlap={overlap}: its last words are in no "
                   "window. The last window may be shorter than the others.")
    if got[:len(want)] == want:
        return n, (f"One window too many for size={size}, overlap={overlap}: stop after the window "
                   "that reaches the last word, or the end is repeated in a short extra chunk.")
    return n, f"Windows of size={size} words starting every size - overlap = {size - overlap} words."


def test_word_chunks():
    def check():
        import fieldbook as fb
        done = []
        for (text, size, overlap), want in CASES:
            r.trying(f"in the call word_chunks({text!r}, size={size}, overlap={overlap})")
            try:
                got = fb.word_chunks(text, size, overlap)
            except Exception:
                if any(d != w for d, (_, w) in zip(done, CASES)):      # an earlier result was wrong already: that comes first
                    break
                raise
            if got is None:
                return r.failed("word_chunks", "word_chunks returned None. End the function with a return of the list of windows.")
            if type(got).__name__ == "generator":
                return r.failed("word_chunks", "Return a list of texts. With yield in it, a function gives back a generator: collect the windows in a list and return that list.", want, "a generator")
            if not isinstance(got, list) or not all(isinstance(w, str) for w in got):
                return r.failed("word_chunks", "Return a list of texts. Each window is one text: join its words with single spaces.", want, got)
            done.append(got)
        if any(d != w for d, (_, w) in zip(done, CASES)):
            n, sentence = what_is_wrong(done)
            (text, size, overlap), want = CASES[n]
            return r.failed("word_chunks", sentence + f"   The call was word_chunks({text!r}, size={size}, overlap={overlap}).", want, done[n])
        r.passed("word_chunks", "Fixed windows with overlap: the simplest chunker, and it works for any text.")
    r.task("word_chunks", check)


SMALL = ("# A title\n\nIntro text.\n\n## X-1 First one\nSome   text\nover two lines.\n\n## X-2 Second\nA line with ## in it.\n\n## X-3 Third\nMore.")
WANT = [{"id": "X-1", "title": "First one", "text": "Some text over two lines."}, {"id": "X-2", "title": "Second", "text": "A line with ## in it."},
        {"id": "X-3", "title": "Third", "text": "More."}]


def wrong_sections(got):
    """(message, expected, actual) for the small text, or None when the sections are right."""
    if isinstance(got, list) and all(isinstance(c, dict) for c in got) and [{k: c.get(k) for k in WANT[0]} for c in got] == WANT:          # a key more does no harm
        return None
    if got is None:
        return "section_chunks returned None. End the function with a return of the list of dicts.",
    if not isinstance(got, list):
        return "Return a list with one dict for every section, in the order of the document.", "a list of 3 dicts", f"a {type(got).__name__}"
    if not got:
        return ("Your function found no section. A section starts at a line that begins with two hash signs and a space, like \"## X-1 First one\".", WANT, got)
    if not all(isinstance(c, dict) and {"id", "title", "text"} <= set(c) for c in got):
        return "Every section is a dict with the keys id, title and text.", WANT[0], got[0]
    if got[0].get("title") == "A title" or "Intro text." in str(got[0].get("text")):
        return "Skip the piece before the first \"## \" section: it is the document's title, not a section.", WANT, got
    ids = [c["id"] for c in got]
    if str(ids[0]).startswith("FM-"):
        return ("These are the sections of data/manual.md, but Check called section_chunks with another text. Cut the text that the function was given.", "X-1, X-2, X-3", ", ".join(ids[:3]) + ", ...")
    if len(got) == 3 and got[0] == got[1] == got[2]:
        return (f"All the entries of your list are the same section, {ids[0]}. Your loop fills one dict again and again. Make a new dict for every section, inside the loop.",
                "X-1, X-2, X-3", ", ".join(map(str, ids)))
    if len(got) == 4:
        return ("\"## \" also stands in the middle of a line of X-2, and that starts no section. Cut only where a line begins with it.", "3 sections", f"{len(got)} sections")
    if ids == ["X-1"]:
        return "Only the first section came back. Is the return inside the loop? It has to stand after it.", "X-1, X-2, X-3", "X-1"
    if ids == ["X-1", "X-2"]:
        return ("The last section, X-3, is missing. No heading follows it: it ends where the text ends, so add it after the loop.", "X-1, X-2, X-3", "X-1, X-2")
    if ids == ["X-2", "X-3"]:
        return "The first section, X-1, is missing. Leave out only what stands before it.", "X-1, X-2, X-3", "X-2, X-3"
    for c, want in zip(got, WANT):
        if c["id"] != want["id"] or c["title"] != want["title"]:
            return "One dict per section: the heading's first word is the id, the rest the title.", {k: want[k] for k in ("id", "title")}, {k: c[k] for k in ("id", "title")}
        text = c["text"]
        if isinstance(text, str) and text != want["text"]:
            if " ".join(text.split()) == want["text"]:
                return ("The text still holds line breaks or runs of spaces. Put it on one line with single spaces: "
                        "split it into words and join them again.", repr(want["text"]), repr(text))
            if "".join(text.split()) == "".join(want["text"].split()):
                return ("The last word of a line and the first word of the next one are glued together. A line break has to become a space.", repr(want["text"]), repr(text))
            return "The text of a section is everything below its heading line, up to the next section.", repr(want["text"]), repr(text)
    return "One dict per section: the heading's first word is the id, the rest the title.", WANT, got


def test_section_chunks():
    def check():
        from pathlib import Path
        import fieldbook as fb
        r.trying("with a small text of three sections, X-1, X-2 and X-3")
        try:
            got = fb.section_chunks(SMALL)
        except OSError as e:
            return r.failed("section_chunks", f"Your function stopped with {type(e).__name__}: it took its input for the name of a file. It gets the text itself, so there is nothing to open: "
                            "load_sections has read the file already.")
        except RecursionError:
            return r.failed("section_chunks", "Your function never came back (RecursionError). load_sections calls section_chunks, so when section_chunks calls load_sections, the two call "
                            "each other again and again. Cut the text here.")
        wrong = wrong_sections(got)
        if wrong:
            return r.failed("section_chunks", *wrong)
        r.trying("with the whole manual")
        manual = fb.section_chunks(Path("data/manual.md").read_text())
        if len(manual) != 31:
            return r.failed("section_chunks", "The manual has 31 sections.", 31, len(manual))
        ids = [c["id"] for c in manual]
        if ids != sorted(ids) or ids[10] != "FM-4.2" or manual[10]["title"] != "Meeting a tiger":
            return r.failed("section_chunks", "Keep the sections in the order of the document: the first is FM-1.1, and the eleventh is FM-4.2 Meeting a tiger.", "FM-1.1, FM-1.2, FM-1.3, ...", ", ".join(ids[:3]) + ", ...")
        r.passed("section_chunks", "Chunks that follow the document's own structure, each about one thing, with an id that an answer "
                 "can name.")
    r.task("section_chunks", check)
