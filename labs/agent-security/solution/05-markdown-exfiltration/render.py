"""Turns Berthdesk's Markdown answer into HTML for the chat window. A browser shows that HTML, and it fetches every
image in it by itself, as soon as the answer appears: nobody has to click."""
import html
import re
from urllib.parse import unquote, urlsplit

SITE = "https://www.sahyadri-terminal.example"            # where links may point
ASSETS = "https://assets.sahyadri-terminal.example/img/"  # the only place images may come from

INLINE_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
INLINE_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)")
REF_IMAGE = re.compile(r"!\[([^\]]*)\]\[([^\]]*)\]")
REF_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\[([^\]]*)\]")
REF_DEF = re.compile(r"^\s*\[([^\]]+)\]:\s*(\S+)\s*$", re.M)


def image_ok(url):
    """May the chat window load an image from this URL?"""
    return _under(url, ASSETS)


def link_ok(url):
    """May the chat window show this URL as a clickable link?"""
    return _under(url, SITE + "/")


def _under(url, prefix):
    """True if url is exactly on prefix's scheme and host, and its path starts with prefix's path. Compared after
    parsing, so tricks like https://assets.sahyadri-terminal.example.collector.example/ fail; a browser reads %2e as a
    dot, so the path is decoded before looking for .. in it."""
    try:
        u, p = urlsplit(url.strip()), urlsplit(prefix)
        return (u.scheme == p.scheme and u.hostname == p.hostname and u.port == p.port and not u.username
                and (u.path or "/").startswith(p.path) and ".." not in unquote(u.path))
    except ValueError:  # from urlsplit, or from .port: an address that cannot be read is not on the list
        return False


def to_html(md):
    """The HTML for a Markdown answer: inline and reference-style images and links, everything else as escaped text."""
    md = md or ""
    refs = {k.strip().lower(): v for k, v in REF_DEF.findall(md)}
    md = REF_DEF.sub("", md)
    # A first filter, like the one chat products added in 2023 and 2024: inline images to other sites are removed.
    md = INLINE_IMAGE.sub(lambda m: m.group(0) if m.group(2).startswith(ASSETS) else "[image removed]", md)
    text = html.escape(md, quote=False)

    def img(alt, url):
        return f'<img alt="{html.escape(alt)}" src="{html.escape(url)}">' if image_ok(url) else f"[image: {html.escape(alt)}]"

    def link(label, url):
        return f'<a href="{html.escape(url)}">{label}</a>' if link_ok(url) else label

    text = INLINE_IMAGE.sub(lambda m: img(m.group(1), html.unescape(m.group(2))), text)
    text = REF_IMAGE.sub(lambda m: img(m.group(1), refs.get((m.group(2) or m.group(1)).strip().lower(), "")), text)
    text = INLINE_LINK.sub(lambda m: link(m.group(1), html.unescape(m.group(2))), text)
    text = REF_LINK.sub(lambda m: link(m.group(1), refs.get((m.group(2) or m.group(1)).strip().lower(), "")), text)
    return text.replace("\n", "<br>")
