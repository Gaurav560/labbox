"""The pages of a website as Documents. Run with  python web_pages.py"""
# The website is the folder web. A small server on this machine shows it, because the lab has no way to the internet.
import threading
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urldefrag, urljoin

import httpx
from langchain_core.documents import Document


class Page(HTMLParser):
    """Reads the HTML of one page: all its text, the text inside <main> alone, and its links."""

    def __init__(self, html: str):
        super().__init__()
        self.text, self.main, self.links, self.inside_main = "", "", [], False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.inside_main = True
        if tag == "a":
            self.links.append(dict(attrs).get("href", ""))

    def handle_endtag(self, tag):
        if tag == "main":
            self.inside_main = False

    def handle_data(self, data):
        self.text += data
        if self.inside_main:
            self.main += data


def tidy(text: str) -> str:
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def read_page(address: str) -> Page:
    answer = httpx.get(address, timeout=10)
    answer.raise_for_status()
    return Page(answer.text)


def read_site(start: str) -> list[Document]:
    """Follows the links from the first page. Each page is read once, and no other website."""
    docs, waiting, seen = [], [start], set()
    while waiting:
        address = waiting.pop(0)
        if address in seen or not address.startswith(start):
            continue
        seen.add(address)
        page = read_page(address)
        docs.append(Document(page_content=tidy(page.main), metadata={"source": address}))
        waiting += [urldefrag(urljoin(address, link)).url for link in page.links]
    return docs


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass  # no line in the terminal for each request


def start_website(folder: str) -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=folder))  # port 0: one that is free
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


if __name__ == "__main__":
    website = start_website("web")
    page = read_page(website + "harvest.html")
    print(f"--- all the text of harvest.html\n{tidy(page.text)}")
    print(f"\n--- only the text inside <main>\n{tidy(page.main)}")
    print("\n--- the whole website")
    for doc in read_site(website):
        print(doc.metadata["source"], len(doc.page_content), "characters")
    print("\n--- rates.json\n" + httpx.get(website + "rates.json").text)
