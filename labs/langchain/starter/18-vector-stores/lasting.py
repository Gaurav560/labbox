"""The notices in a store that lasts. The first run embeds them and writes a file, later runs read it.

python lasting.py           asks what the tractor costs
python lasting.py 1,100     the rent has changed: puts up a new notice first
"""
import sys
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

from boards import NOTICES, show

FILE = Path("boards.json")
QUESTION = "What does the tractor cost?"


def open_store() -> InMemoryVectorStore:
    """The store from the file, or a new one with all notices if there is no file yet."""
    embeddings = OpenAIEmbeddings(model="ai-embed")
    if FILE.exists():
        store = InMemoryVectorStore.load(str(FILE), embeddings)
        print(f"{len(store.store)} notices read from {FILE}, none had to be embedded")
        return store
    store = InMemoryVectorStore(embeddings)
    store.add_documents(NOTICES)
    store.dump(str(FILE))
    print(f"{len(store.store)} notices embedded and saved in {FILE}, {FILE.stat().st_size // 1000} kB")
    return store


store = open_store()
if len(sys.argv) > 1:
    text = f"A tractor can be rented for Rs {sys.argv[1]} a day."
    extra = store.add_documents([Document(text, metadata={"board": "office"})])      # without an id
    show("the new notice was only added:", store.similarity_search_with_score(QUESTION, k=2))
    store.delete(extra)                                                             # take it out again
    store.add_documents([Document(text, id="tractor", metadata={"board": "office"})])  # the id of the old notice
    store.dump(str(FILE))
    show("the new notice took the place of the old one:", store.similarity_search_with_score(QUESTION, k=2))
else:
    show(QUESTION, store.similarity_search_with_score(QUESTION, k=2))
