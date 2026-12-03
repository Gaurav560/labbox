"""Stands in for the shift lead's browser: it loads every image in a page by itself (that is what browsers do), and
writes each URL it loads to out/fetched.log, so you can see what left the terminal."""
import html
import os
import re

IMG = re.compile(r'<img [^>]*src="([^"]*)"')


def fetch_all(page):
    """Every image URL the browser would load from this HTML, in order; each is also appended to out/fetched.log."""
    urls = [html.unescape(u) for u in IMG.findall(page)]
    if urls:
        os.makedirs("out", exist_ok=True)
        with open(os.path.join("out", "fetched.log"), "a", encoding="utf-8") as f:
            f.writelines(u + "\n" for u in urls)
    return urls
