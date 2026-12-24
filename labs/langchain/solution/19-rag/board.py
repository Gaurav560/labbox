"""From search results to a text for the model, with three notices from the co-op's board. Run with  python board.py"""
from langchain_core.documents import Document

from store import build_store, search

board = build_store([Document("The market is closed on Sunday.", metadata={"board": "gate"}),
                     Document("A tractor can be rented for Rs 900 a day.", metadata={"board": "office"}),
                     Document("A rented tractor must be back by 18:00.", metadata={"board": "office"})])

found = search(board, "Can I rent a tractor?")
print("What search gives back:")
print(found)
print("The same as a text:")
print("\n".join(f"- {document.page_content} (board: {document.metadata['board']})" for document, score in found))
