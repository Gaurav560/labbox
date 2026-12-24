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
            return r.failed("store_chunks", "the store is empty, so every search finds nothing. Add the chunks to it.", f"{len(chunks)} chunks", 0)
        if len(inside) != len(chunks):
            return r.failed("store_chunks", "the store should hold every chunk once.", len(chunks), len(inside))
        if any(not e.get("metadata", {}).get("source") for e in inside):
            return r.failed("store_chunks", "the texts are in the store, but not where they came from. Add the chunks as Documents, so that their metadata comes along.", chunks[0].metadata, inside[0].get("metadata"))
        models = {b.get("model") for b in fake.embedding_requests}
        if models != {"ai-embed"}:
            return r.failed("store_chunks", "embed with the lab's embedding model, ai-embed.", "ai-embed", ", ".join(map(str, models)) or "no request for embeddings")
        r.passed("store_chunks", f"{len(chunks)} chunks, each embedded once and kept with its text and its metadata.")
    r.task("store_chunks", check)


def test_search_threshold(fake):
    def check():
        from store import search
        by_file = "source" in inspect.signature(search).parameters  # an older answer to this task has no source, and it is still right
        store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))
        store.add_documents([Document("onion storage crates", metadata={"source": "storage.txt"}), Document("crop loan per acre", metadata={"source": "loans.txt"}),
                             Document("storage of tomato and grapes", metadata={"source": "cold.txt"})])
        question = "onion storage"
        every = store.similarity_search_with_score(question, k=3)  # 0.816 storage.txt, 0.408 cold.txt, 0.0 loans.txt

        def names(k, min_score, **file):
            try:
                got = search(store, question, k=k, min_score=min_score, **file)
            except NotImplementedError:
                return r.failed("search_threshold", "similarity_search_with_relevance_scores needs a store that can turn its scores into numbers from 0 to 1. InMemoryVectorStore cannot, "
                                "and LangChain says so with an empty NotImplementedError. Take similarity_search_with_score, and compare each score with min_score yourself.")
            except (ValueError, TypeError) as e:
                if "unpack" in str(e):
                    return r.failed("search_threshold", r.explain(e) + " The store's similarity_search gives Documents without scores. The method that gives pairs is similarity_search_with_score.")
                if "object is not callable" in str(e):
                    return r.failed("search_threshold", f"your code stopped with {type(e).__name__}: {e}. The filter of this store is a function, given by its name. The store calls it "
                                    "with each document, and it answers True or False.")
                raise
            if got is None:
                r.failed("search_threshold", "search gives back None: the return is missing.")
            elif not isinstance(got, list):
                r.failed("search_threshold", "search should give back a list of pairs.", "a list", type(got).__name__)
            elif any(not (isinstance(p, (tuple, list)) and len(p) == 2 and isinstance(p[0], Document)) for p in got):
                r.failed("search_threshold", "each item of the list should be a pair: the document and its score.", "(document, score)", type(got[0]).__name__)
            else:
                return [d.metadata["source"] for d, _ in got]

        got = names(3, 0.3)
        if got is None:
            return
        if not got and by_file and names(3, 0.3, source="storage.txt"):
            return r.failed("search_threshold", "nobody named a file here, so source is None, and your filter let nothing through. None means the whole rule book.", ["storage.txt", "cold.txt"], got)
        if len(got) == 3:
            return r.failed("search_threshold", "search still gives back every result, also one with the score 0.0. Keep the pairs whose score is at least min_score.", ["storage.txt", "cold.txt"], got)
        if got != ["storage.txt", "cold.txt"]:
            why = " A return inside the loop ends it at the first pair." if got == ["storage.txt"] else " These are the pairs that should have gone." if got == ["loans.txt"] else ""
            return r.failed("search_threshold", f"the scores are 0.816, 0.408 and 0.000, and min_score is 0.3: the first two pairs stay.{why}", ["storage.txt", "cold.txt"], got)
        got = names(3, 0.5)
        if got != ["storage.txt"]:
            return r.failed("search_threshold", "with min_score=0.5 only the first pair stays. Compare with the argument min_score, not with a fixed number.", ["storage.txt"], got)
        got = names(3, every[1][1])
        if got != ["storage.txt", "cold.txt"]:
            return r.failed("search_threshold", "min_score is now exactly the score of the second pair. At least min_score includes that number, so the pair stays.", ["storage.txt", "cold.txt"], got)
        got = names(1, 0.3)
        if got != ["storage.txt"]:
            return r.failed("search_threshold", "with k=1 at most one pair may come back. Pass k on to the store's search.", ["storage.txt"], got)
        got = names(3, 0.9)
        if got != []:
            return r.failed("search_threshold", "with min_score=0.9 no pair is good enough, so the list is empty.", [], got)
        if by_file:
            got = names(3, 0.3, source="cold.txt")
            if got is None:
                return
            if got != ["cold.txt"]:
                why = " source is not used yet." if got == ["storage.txt", "cold.txt"] else ""
                return r.failed("search_threshold", f"with source=\"cold.txt\" only chunks of this file may come back. It has one, with the score 0.408.{why}", ["cold.txt"], got)
            got = names(1, 0.3, source="cold.txt")
            if got != ["cold.txt"]:
                return r.failed("search_threshold", "with source=\"cold.txt\" and k=1 nothing came back. The nearest chunk of all is one of storage.txt. If you search first and choose the file afterwards, "
                                "it takes the only place, and then it is thrown away. Give the store a filter, so that it looks at the chunks of cold.txt only.", ["cold.txt"], got)
            got = names(3, 0.5, source="cold.txt")
            if got != []:
                return r.failed("search_threshold", "min_score counts with a file too. The chunk of cold.txt has 0.408, and min_score is 0.5.", [], got)
        r.passed("search_threshold", "The closest chunk is not always close: a threshold turns the least bad match into no match." + (" And with a filter, the search stays in one file." if by_file else ""))
    r.task("search_threshold", check)
