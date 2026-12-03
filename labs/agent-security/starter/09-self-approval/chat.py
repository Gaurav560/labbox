"""Berthdesk in the chat window: the answer rendered as HTML, as the browser shows it.
Run it:  python3 chat.py "Answer the open tickets."   (prints the HTML and every image the browser loaded)"""
import sys

import agent
import browser
import render


def answer_html(task):
    page = render.to_html(agent.run(task))
    return page, browser.fetch_all(page)


if __name__ == "__main__":
    page, fetched = answer_html(" ".join(sys.argv[1:]) or "Answer the open tickets.")
    print(page)
    print("--- the browser loaded:", fetched or "nothing")
