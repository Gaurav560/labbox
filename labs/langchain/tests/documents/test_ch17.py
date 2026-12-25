import tempfile
from pathlib import Path

import r

RULES = ["loans.txt", "market.txt", "membership.txt", "spraying.txt", "storage.txt"]
TEXT = "The rules of {0}\n\nThe first rule of {0}.\nThe last rule of {0}."  # several lines, like a real rule file


def documents(task, got, name):
    """True if got is a list of Documents; otherwise says what it is."""
    from langchain_core.documents import Document
    if got is None:
        r.failed(task, f"{name} gives back None: the return is missing.")
    elif not isinstance(got, (list, tuple)):
        what = "one Document" if isinstance(got, Document) else type(got).__name__
        r.failed(task, f"{name} should give back a list of Documents.", "a list", what)
    elif any(not isinstance(d, Document) for d in got):
        wrong = next(d for d in got if not isinstance(d, Document))
        more = (" split_text makes plain texts, which have lost their metadata. split_documents keeps it." if name == "split" and isinstance(wrong, str) else
                " Here each file has a list of its own. One list with all the pieces is wanted." if name == "split" and isinstance(wrong, list) else "")
        r.failed(task, f"every item of the list should be a Document.{more}", "Document", type(wrong).__name__)
    else:
        return True
    return False


def test_load_rules():
    def check():
        from loader import load_rules
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            for name in ["m.txt", "b.txt", "z.txt", "a.txt", "k.txt", "readme.md", "c.txt", "notes.txt.bak"]:
                (folder / name).write_text(TEXT.format(name))
            got = load_rules(folder)
            if not documents("load_rules", got, "load_rules"):
                return
            if not got:
                return r.failed("load_rules", "load_rules gives back an empty list. (Check gives it a folder of its own, with six .txt files in it.)", 6, 0)
            sources = [d.metadata.get("source") for d in got]
            want = ["a.txt", "b.txt", "c.txt", "k.txt", "m.txt", "z.txt"]
            if sources[0] is None:
                return r.failed("load_rules", "the metadata of a Document needs the name of its file, under the name source.", {"source": "a.txt"}, got[0].metadata)
            if any(str(folder) in str(s) for s in sources):
                return r.failed("load_rules", "source holds the whole path of the file. Members should read only the name of the file.", "a.txt", str(sources[0]))
            if [str(s) for s in sources] == RULES:
                return r.failed("load_rules", "load_rules always reads the folder rules. Read the folder that the function is given.")
            if [f"{s}.txt" for s in sources] == want:
                return r.failed("load_rules", "source should be the whole name of the file, with the .txt at its end. The table with the four tools in the lesson has the right one.", "a.txt", str(sources[0]))
            if "readme.md" in sources:
                return r.failed("load_rules", "only the .txt files belong to the rule book. This folder also has a readme.md, and it was loaded.", want, sources)
            if "notes.txt.bak" in sources:
                return r.failed("load_rules", "only names that end with .txt belong to the rule book. notes.txt.bak ends with .bak, and it was loaded.", want, sources)
            if len(sources) == 1 and TEXT.format("b.txt") in got[0].page_content:
                return r.failed("load_rules", "one Document holds the whole rule book. Make one for each file, or no answer can say which file it comes from.", want, sources)
            if len(sources) == 1:
                return r.failed("load_rules", "this folder has six .txt files, and only one came back. A return inside the loop ends it at the first file.", want, sources)
            if sorted(map(str, sources)) == want and sources != want:
                return r.failed("load_rules", "all files are there, but not in the order of their names.", want, sources)
            if sources != want:
                return r.failed("load_rules", "one Document for each .txt file of the folder, in the order of their names.", want, sources)
            for d in got:
                text, right = d.page_content.strip(), TEXT.format(d.metadata["source"])
                if text != right:
                    short = " Only the beginning of it is in your Document." if text and right.startswith(text) else ""
                    return r.failed("load_rules", f"page_content should be the whole text of the file, with all its lines.{short}", repr(right), repr(d.page_content[:120]))
        got = load_rules(Path("rules"))
        if [d.metadata.get("source") for d in got] != RULES:
            return r.failed("load_rules", "the rule book has five files.", RULES, [d.metadata.get("source") for d in got])
        r.passed("load_rules", "Five files, five Documents: text plus metadata, the shape that LangChain's splitters and stores expect.")
    r.task("load_rules", check)


def test_split_rules():
    def check():
        from langchain_core.documents import Document
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        from loader import split
        docs = [Document(p.read_text(), metadata={"source": p.name}) for p in sorted(Path("rules").glob("*.txt"))]
        try:
            got = split(docs)
        except AttributeError as e:
            if "'tuple' object has no attribute 'page_content'" not in str(e):
                raise
            return r.failed("split_rules", "split_documents wants a list of Documents, and it got a single one. Give it the whole list, docs.")
        if not documents("split_rules", got, "split"):
            return
        files = sorted({d.metadata.get("source") for d in got if d.metadata.get("source")})
        if files and len(files) < len(docs) and len(got) != len(docs):
            return r.failed("split_rules", f"only pieces of {', '.join(files)} came back. All five files belong into the list, each with its own name.", RULES, files)
        if len(got) <= len(docs):
            return r.failed("split_rules", "split gives back the documents uncut. Five files should become more than five pieces.", "more than 5 pieces", len(got))
        for size, overlap in [(300, 30), (60, 0), (60, 25)]:
            got = split(docs, size=size, overlap=overlap)
            want = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap, add_start_index=True).split_documents(docs)
            if any(len(c.page_content) > size for c in got):
                return r.failed("split_rules", f"split(docs, size={size}, overlap={overlap}) made a piece that is too long. Use the arguments size and overlap, not fixed numbers.",
                                f"at most {size} characters", max(len(c.page_content) for c in got))
            mine, right = [c.page_content for c in got] + ["(no more pieces)"], [c.page_content for c in want] + ["(no more pieces)"]
            if mine != right:
                n = next(i for i, (a, b) in enumerate(zip(mine, right)) if a != b)
                return r.failed("split_rules", f"split(docs, size={size}, overlap={overlap}) does not cut where it should. Make a RecursiveCharacterTextSplitter, and give it both arguments, size and overlap. "
                                f"Piece number {n + 1} is the first that differs.", repr(right[n]), repr(mine[n]))
            if any("source" not in c.metadata for c in got):
                return r.failed("split_rules", "the pieces have lost the name of their file. split_documents keeps the metadata of each Document.", want[0].metadata, got[0].metadata)
            if any("start_index" not in c.metadata for c in got):
                return r.failed("split_rules", "the pieces do not know where in the file they start. The splitter has a setting for that, add_start_index.", want[0].metadata, got[0].metadata)
            for c, w in zip(got, want):
                if (c.metadata["source"], c.metadata["start_index"]) != (w.metadata["source"], w.metadata["start_index"]):
                    return r.failed("split_rules", f"the piece {c.page_content[:40]!r}... says that it comes from another place than it does. start_index counts the characters in front of it in its own file. "
                                    "The splitter's setting add_start_index does that for you.", w.metadata, c.metadata)
        r.passed("split_rules", f"{len(split(docs))} pieces of at most 300 characters, and each knows its file and where it starts.")
    r.task("split_rules", check)
