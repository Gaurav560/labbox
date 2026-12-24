"""Six notices from two boards, and a search on one board only. Run with  python boards.py"""
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

NOTICES = [Document("The market is closed on Sunday.", id="sunday", metadata={"board": "gate"}),
           Document("Lorries wait behind the white line.", id="lorries", metadata={"board": "gate"}),
           Document("The gate closes at 19:00.", id="gate", metadata={"board": "gate"}),
           Document("A tractor can be rented for Rs 900 a day.", id="tractor", metadata={"board": "office"}),
           Document("The office is open from 9:00 to 17:00.", id="hours", metadata={"board": "office"}),
           Document("Lost: a black umbrella, near the weighing scale.", id="umbrella", metadata={"board": "office"})]


def show(title: str, pairs: list[tuple[Document, float]]) -> None:
    print(title)
    for document, score in pairs:
        print(f"  {score:.3f}  {document.page_content}  (board: {document.metadata['board']})")
    if not pairs:
        print("  nothing")


def at_the_office(document: Document) -> bool:
    return document.metadata["board"] == "office"


if __name__ == "__main__":
    store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))
    store.add_documents(NOTICES)
    question = "When do you close?"
    print(question)
    nearest = store.similarity_search_with_score(question, k=2)
    show("both boards:", nearest)
    show("only the office, with a filter:", store.similarity_search_with_score(question, k=2, filter=at_the_office))
    show("search first, then choose the office:", [(doc, score) for doc, score in nearest if at_the_office(doc)])
