import inspect
from pathlib import Path

import r
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings


def test_store_chunks(fake):
    def check():
        from loader import load_rules, split
        from store import build_store
        fake.reset()
        chunks = split(load_rules(Path("rules")))
        try:
            store = build_store(chunks)
        except AttributeError as e:
            if "'tuple' object has no attribute 'page_content'" not in str(e):
                raise
            return r.failed("store_chunks", "add_documents wants a list of Documents, and it got a single one. The chunks are a list already: give it all of them in one call.")
        if store is None:
            return r.failed("store_chunks", "build_store gives back None: the return is missing.")
        if isinstance(store, list):
            return r.failed("store_chunks", "build_store gives back a list. add_documents returns the ids of the new entries; give back the store itself.", "the store", store[:2])
        if not hasattr(store, "similarity_search_with_score"):
            return r.failed("store_chunks", "build_store should give back the store.", "an InMemoryVectorStore", type(store).__name__)
        inside = list(getattr(store, "store", {}).values())
        if not inside:
            why = (" The chunks stand where the embedding model belongs: a new store takes only that, and stays empty until you add something."
                   if isinstance(getattr(store, "embedding", None), list) else " Add the chunks to it.")
            return r.failed("store_chunks", "the store is empty, so every search finds nothing." + why, f"{len(chunks)} chunks", 0)
        if len(inside) != len(chunks):
            why = " Only the first one is in it: a return inside a loop ends the loop too early." if len(inside) == 1 else ""
            return r.failed("store_chunks", "the store should hold every chunk once." + why, len(chunks), len(inside))
        if any(not e.get("metadata", {}).get("source") for e in inside):
            return r.failed("store_chunks", "the texts are in the store, but not where they came from. Add the chunks as Documents, so that their metadata comes along.", chunks[0].metadata, inside[0].get("metadata"))
        if lost := [name for name in chunks[0].metadata if name not in inside[0]["metadata"]]:
            return r.failed("store_chunks", f"a part of the metadata is gone: {', '.join(lost)}. Add the chunks as they are, so that all of it comes along.", chunks[0].metadata, inside[0]["metadata"])
        models = {b.get("model") for b in fake.embedding_requests}
        if models != {"ai-embed"}:
            return r.failed("store_chunks", "embed with the lab's embedding model, ai-embed.", "ai-embed", ", ".join(map(str, models)) or "no request for embeddings")
        again = len(build_store(chunks[:3]).store)
        if again != 3:
            return r.failed("store_chunks", f"called a second time, with 3 chunks, your function gives back a store that holds {again}. The old chunks are still in it. Make a new store inside the function.", 3, again)
        r.passed("store_chunks", f"{len(chunks)} chunks, each embedded once and kept with its text and its metadata.")
    r.task("store_chunks", check)


class Said(Exception):
    """The learner has a message already."""


def test_search_threshold(fake):
    def say(message, *values):
        r.failed("search_threshold", message, *values)
        raise Said

    def check():
        from store import search
        by_file = "source" in inspect.signature(search).parameters  # an older answer to this task has no source, and it is still right
        store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))
        far = Document("storage of tomato and grapes", metadata={"source": "cold.txt"})
        store.add_documents([Document("onion storage crates", metadata={"source": "storage.txt"}), Document("crop loan per acre", metadata={"source": "loans.txt"}), far])
        question = "onion storage"
        every = store.similarity_search_with_score(question, k=3)  # 0.816 storage.txt, 0.408 cold.txt, 0.0 loans.txt

        def names(k, min_score, where=store, **file):
            try:
                got = search(where, question, k=k, min_score=min_score, **file)
            except NotImplementedError:
                say("similarity_search_with_relevance_scores needs a store that can turn its scores into numbers from 0 to 1. InMemoryVectorStore cannot, "
                    "and LangChain says so with an empty NotImplementedError. Take similarity_search_with_score, and compare each score with min_score yourself.")
            except (ValueError, TypeError) as e:
                if "unpack" in str(e):
                    say(r.explain(e) + " The store's similarity_search gives Documents without scores. The method that gives pairs is similarity_search_with_score.")
                if "object is not callable" in str(e) or "missing 1 required positional argument" in str(e):
                    say(f"your code stopped with {type(e).__name__}: {e}. The filter of this store is a function, given by its name, without brackets. The store calls it "
                        "with each document, and it answers True or False.")
                raise
            if got is None:
                say("search gives back None: the return is missing." if min_score < 0.9 else "with min_score=0.9 no pair is good enough, and search gives back None. For no match the answer is an empty list.")
            if not isinstance(got, list):
                say("search should give back a list of pairs.", "a list", type(got).__name__)
            if any(not (isinstance(p, (tuple, list)) and len(p) == 2 and isinstance(p[0], Document)) for p in got):
                say("each item of the list should be a pair: the document and its score.", "(document, score)", type(got[0]).__name__)
            return [d.metadata["source"] for d, _ in got]

        got = names(3, 0.3)
        if not got and by_file and names(3, 0.3, source="storage.txt"):
            say("nobody named a file here, so source is None, and your filter let nothing through. None means the whole rule book.", ["storage.txt", "cold.txt"], got)
        if len(got) == 3:
            say("search still gives back every result, also one with the score 0.0. Keep the pairs whose score is at least min_score.", ["storage.txt", "cold.txt"], got)
        if got != ["storage.txt", "cold.txt"]:
            why = {"storage.txt": " A return inside the loop ends it at the first pair.", "loans.txt": " These are the pairs that should have gone.",
                   "cold.txt storage.txt": " They stay in the order of the store, the best one first."}.get(" ".join(got), "")
            say(f"the scores are 0.816, 0.408 and 0.000, and min_score is 0.3: the first two pairs stay.{why}", ["storage.txt", "cold.txt"], got)
        got = names(3, 0.5)
        if got != ["storage.txt"]:
            say("with min_score=0.5 only the first pair stays. Compare with the argument min_score, not with a fixed number.", ["storage.txt"], got)
        got = names(3, every[1][1])
        if got != ["storage.txt", "cold.txt"]:
            say("min_score is now exactly the score of the second pair. At least min_score includes that number, so the pair stays.", ["storage.txt", "cold.txt"], got)
        got = names(1, 0.3)
        if got != ["storage.txt"]:
            say("with k=1 at most one pair may come back. Pass k on to the store's search.", ["storage.txt"], got)
        got = names(3, 0.9)
        if got != []:
            say("with min_score=0.9 no pair is good enough, so the list is empty.", [], got)
        if by_file:
            got = names(3, 0.3, source="cold.txt")
            if got != ["cold.txt"]:
                why = " source is not used yet." if got == ["storage.txt", "cold.txt"] else ""
                say(f"with source=\"cold.txt\" only chunks of this file may come back. It has one, with the score 0.408.{why}", ["cold.txt"], got)
            got = names(1, 0.3, source="cold.txt")
            if got != ["cold.txt"]:
                say("with source=\"cold.txt\" and k=1 nothing came back. The nearest chunk of all is one of storage.txt. If you search first and choose the file afterwards, "
                    "it takes the only place, and then it is thrown away. Give the store a filter, so that it looks at the chunks of cold.txt only.", ["cold.txt"], got)
            got = names(3, 0.5, source="cold.txt")
            if got != []:
                say("min_score counts with a file too. The chunk of cold.txt has 0.408, and min_score is 0.5.", [], got)
            big = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))
            big.add_documents([Document(f"onion storage crates, rule {n}", metadata={"source": "old-cold.txt"}) for n in range(120)] + [far])
            got = names(1, 0.3, big, source="cold.txt")
            if got == ["old-cold.txt"]:
                say("a chunk of old-cold.txt came back, although source is \"cold.txt\". Compare the whole name of the file, with ==.", ["cold.txt"], got)
            if got != ["cold.txt"]:
                say("in a bigger store, 120 chunks of another file are nearer than the one of cold.txt. With source=\"cold.txt\" and k=1 nothing came back. To ask for some more and choose "
                    "the file afterwards helps only sometimes. Give the store a filter, so that it looks at the chunks of cold.txt only.", ["cold.txt"], got)
        r.passed("search_threshold", "The closest chunk is not always close: a threshold turns the least bad match into no match." + (" And with a filter, the search stays in one file." if by_file else ""))

    def quietly():
        try:
            check()
        except Said:
            pass
    r.task("search_threshold", quietly)
