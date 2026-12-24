"""The notice board of the co-op's office as a small vector store. Run with  python notices.py"""
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

notices = [Document("The market is closed on Sunday.", metadata={"board": "gate"}),
           Document("A tractor can be rented for Rs 900 a day.", metadata={"board": "office"}),
           Document("Lost: a black umbrella, near the weighing scale.", metadata={"board": "office"})]

store = InMemoryVectorStore(OpenAIEmbeddings(model="ai-embed"))  # an empty store that knows which model to embed with
store.add_documents(notices)                                     # embeds every text and keeps it

for question in ["Where can I borrow a machine for ploughing?", "Who won the cricket match?"]:
    print(question)
    for document, score in store.similarity_search_with_score(question, k=2):
        print(f"  {score:.3f}  {document.page_content}  (board: {document.metadata['board']})")
