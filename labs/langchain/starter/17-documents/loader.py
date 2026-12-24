"""The co-op's rule book as LangChain Documents, cut into pieces small enough to search."""
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def load_rules(folder: Path) -> list[Document]:
    """One Document per .txt file, in name order, with the file name as its source."""
    # TODO (task load_rules): turn every rule file of the folder into a Document that knows its file's name.
    return []


def split(docs: list[Document], size: int = 300, overlap: int = 30) -> list[Document]:
    """Pieces of at most size characters, overlapping by overlap, each remembering its source and start."""
    # TODO (task split_rules): cut the documents into pieces that still know their file, and where in it they start.
    return docs
