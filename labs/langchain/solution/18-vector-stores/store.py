"""The rule book's pieces, embedded once and searched by meaning."""
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

MIN_SCORE = 0.3  # cosine similarity; chosen from real scores in this chapter


def build_store(chunks: list[Document]) -> InMemoryVectorStore:
    """Embeds every chunk with the gateway's embedding model and keeps vector, text and metadata together."""
    store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))
    store.add_documents(chunks)
    return store


def search(store: InMemoryVectorStore, question: str, k: int = 3, min_score: float = MIN_SCORE,
           source: str | None = None) -> list[tuple[Document, float]]:
    """The k closest chunks whose score is at least min_score, best first. If source names a file, only its chunks count."""
    def wanted(document: Document) -> bool:
        return source is None or document.metadata["source"] == source

    found = store.similarity_search_with_score(question, k=k, filter=wanted)
    return [(document, score) for document, score in found if score >= min_score]
