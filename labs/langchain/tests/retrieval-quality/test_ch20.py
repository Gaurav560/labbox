import r


def test_hit_rate():
    def check():
        from quality import hit_rate
        answers = {"a": ["x.txt", "y.txt"], "b": ["x.txt", "y.txt"], "c": ["x.txt", "y.txt"], "d": ["y.txt", "x.txt"], "e": [], "f": ["x.txt", "x.txt", "y.txt"]}
        golden = [("a", "x.txt"), ("b", "y.txt"), ("c", "z.txt"), ("d", "x.txt")]
        asked = []

        def sources_for(question):
            if question not in answers:
                raise ValueError(f"sources_for was asked {question!r}, and that is not one of the golden questions. Each item of golden is a pair: the question, then the file.")
            asked.append(question)
            return list(answers[question])

        sources_for.__qualname__ = "sources_for"
        try:
            got = [hit_rate(sources_for, golden, 1)]
            first = list(asked)
            got.append(hit_rate(sources_for, golden, 2))
        except IndexError as e:
            return r.failed("hit_rate", r.explain(e) + " One item at place k can be missing. A slice up to k takes the first k items, or fewer if there are not so many.")
        if not asked:
            return r.failed("hit_rate", f"hit_rate gives back {got[0]} without asking a single question. Call sources_for with each question of golden.")
        if None in got:
            return r.failed("hit_rate", "hit_rate gives back None: the return is missing.")
        if len(first) < len(golden):
            return r.failed("hit_rate", "only some of the questions were asked. A return inside the loop ends it too early.", f"{len(golden)} questions", len(first))
        want = [0.25, 0.75]
        if got != want:
            hint = {(1, 3): "These are the numbers of hits. A rate is the share: divide by the number of questions.",
                    (25.0, 75.0): "These are percent. Give back the share, a number from 0 to 1.",
                    (0.25, 0.25): "The second number did not grow. With k=2 the first two files count, so take a slice up to k.",
                    (0.25, 0.5): "This looks only at the file in place k. All of the first k files count, so take a slice up to k.",
                    (0.75, 0.75): "The first number is too high. With k=1 only the first file counts, so take a slice up to k.",
                    (0.0, 0.0): "No hit was counted, although the file x.txt stands first for question a. (Or the share was cut to a whole number: // does that, / does not.)",
                    (0.0, 0.25): "The slice is one file too short. [:k] holds exactly the first k.",
                    (1.0, 1.5): "You divide by k. A share of the questions is wanted, so divide by how many questions there are.",
                    (0.2, 0.8): "The share is rounded. Leave it as it comes: main.py rounds when it prints.",
                    (0.5, 0.5): "This looks at the second file. Python counts from 0, and a slice up to k holds the first k files."}
            why = hint.get(tuple(got), "A hit is a question whose expected file is among the first k. Count the hits, and divide by the number of questions.")
            return r.failed("hit_rate", f"four questions; with k=1 one of them is a hit, with k=2 three are. {why}", "k=1: 0.25, k=2: 0.75", f"k=1: {got[0]}, k=2: {got[1]}")
        got = hit_rate(sources_for, [("a", "x.txt"), ("e", "x.txt")], 2)
        if got != 0.5:
            return r.failed("hit_rate", "two questions, and for the second one the search finds nothing at all. That is no hit, so the share is a half.", 0.5, got)
        got = hit_rate(sources_for, [("f", "x.txt"), ("e", "x.txt")], 3)
        if got != 0.5:
            return r.failed("hit_rate", "for the first question the search finds two pieces of the right file. That is one question with a hit, not two hits. Ask whether the file is among them, and do not count how often.", 0.5, got)
        r.passed("hit_rate", "One number for the quality of a search: change something, measure again, and see whether it went up.")
    r.task("hit_rate", check)


def test_titled_chunks():
    def check():
        from langchain_core.documents import Document
        from quality import titled_chunks
        texts = ["Cold storage\n\nThe charge is Rs 2.", "Bookings of more than 50 crates need approval.", "The rules of Cold storage change in May."]
        chunks = [Document(t, metadata={"source": "storage.txt", "start_index": i}) for i, t in enumerate(texts)] + [Document("Bring two photographs.", metadata={"source": "membership.txt", "start_index": 9})]
        before = [c.page_content for c in chunks]
        try:
            got = titled_chunks(chunks, {"storage.txt": "Cold storage", "membership.txt": "Membership"})
        except KeyError as e:
            if e.args == ("source",):
                return r.failed("titled_chunks", "titles was asked for the word source. Take the name of the file out of the chunk's metadata first, and ask titles for that name.", "titles for storage.txt", "titles for source")
            raise
        if got is None:
            return r.failed("titled_chunks", "titled_chunks gives back None: the return is missing.")
        if not isinstance(got, list) or any(not isinstance(c, Document) for c in got):
            wrong = type(got).__name__ if not isinstance(got, list) else next(type(c).__name__ for c in got if not isinstance(c, Document))
            return r.failed("titled_chunks", "titled_chunks should give back a list of Documents.", "Document", wrong)
        new = [c.page_content for c in got]
        want = [texts[0], "Cold storage: " + texts[1], "Cold storage: " + texts[2], "Membership: Bring two photographs."]
        if [c.page_content for c in chunks] != before:
            return r.failed("titled_chunks", "the chunks you were given have changed. Make new Documents, and leave the old ones as they are: the plain store is built from them.", before[1], chunks[1].page_content)
        if new == before:
            return r.failed("titled_chunks", "the chunks came back without a title.", want[1], new[1])
        if len(new) != len(want):
            why = " A return inside the loop ends it at the first chunk." if len(new) == 1 else ""
            return r.failed("titled_chunks", f"four chunks went in, and {len(new)} came back.{why}", len(want), len(new))
        for mine, right, old in zip(new, want, before):
            if mine != right:
                why = (r.NO_F if r.without_f(mine) else
                       "the title is not the name of the file. Look the name up in titles." if mine.startswith(("storage.txt", "membership.txt")) else
                       "this chunk begins with its title already, so its text stays as it is." if right == old else
                       "this chunk has the title in the middle, but it does not begin with it. It needs the title in front too." if "Cold storage" in old and mine == old else
                       "in front of the text belong the title of its own file, a colon and a space.")
                return r.failed("titled_chunks", why, repr(right), repr(mine))
        if [c.metadata for c in got] != [c.metadata for c in chunks]:
            more = set(got[1].metadata) - set(chunks[1].metadata)
            return r.failed("titled_chunks", f"the metadata has something new in it: {', '.join(sorted(more))}. It should stay the same as before; the title belongs into the text." if more else
                            "the new chunks have lost some of their metadata, and with it their file or their place in it.", chunks[1].metadata, got[1].metadata)
        r.passed("titled_chunks", "A piece cut from the middle of a file now says what it is about, and is found for more questions.")
    r.task("titled_chunks", check)
