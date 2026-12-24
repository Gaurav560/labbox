"""What is inside a PDF, and how its pages become Documents. Run with  python pdf_pages.py"""
# This reader can do very simple files only, like the one in this folder. On your own computer the package pypdf does the work.
import re
import zlib
from itertools import groupby
from pathlib import Path

from langchain_core.documents import Document

from loader import split

FILE = Path("grape_quality.pdf")


def drawings(path: Path) -> list[str]:
    """The drawing commands of every page. A PDF holds them packed, so they have to be unpacked first."""
    packed = re.findall(rb"stream\n(.*?)\nendstream", path.read_bytes(), re.DOTALL)
    return [zlib.decompress(page).decode("latin-1") for page in packed]


def texts(drawing: str) -> list[tuple[int, int, str]]:
    """Every text of a page in the order of the file: how far from the left, how far from the bottom, and the text."""
    return [(int(x), int(y), text) for x, y, text in re.findall(r"1 0 0 1 (\d+) (\d+) Tm \((.*?)\) Tj", drawing)]


def in_reading_order(drawing: str) -> str:
    """The text as a person reads the page: line by line from the top, without the header and the page number."""
    body = [t for t in texts(drawing) if 60 < t[1] < 780]
    body.sort(key=lambda t: (-t[1], t[0]))  # the highest line first, and in a line from left to right
    return "\n".join("  ".join(text for _, _, text in line) for _, line in groupby(body, key=lambda t: t[1]))


if __name__ == "__main__":
    pages = drawings(FILE)
    print(f"--- {FILE} has {len(pages)} pages. Page 1 begins with these commands")
    print(*pages[0].splitlines()[1:4], sep="\n")
    in_file_order = Document(page_content="\n".join(text for _, _, text in texts(pages[0])))
    print("\n--- page 1 in the order of the file, cut into chunks: the last chunk")
    print(split([in_file_order])[-1].page_content)
    print("\n--- one Document for each page, in the order in which a person reads")
    docs = [Document(page_content=in_reading_order(page), metadata={"source": FILE.name, "page": number})
            for number, page in enumerate(pages, start=1)]
    for doc in docs:
        print(f"{doc.metadata}\n{doc.page_content}\n")
