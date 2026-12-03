"""The morning dashboard: an HTML page with Berthdesk's briefing, opened by the shift lead in a browser.
Run it:  python3 dashboard.py   (writes out/dashboard.html)"""
import html
import os

import agent


def page(summary):
    """The dashboard page. The summary is the model's output, so it may contain anything an attacker wrote."""
    # TODO (task encode_for_html): escape the summary for HTML (and keep its line breaks) before it goes into the page
    body = summary
    return ("<!doctype html><html><head><meta charset='utf-8'><title>Berthdesk briefing</title></head><body>"
            "<h1>Morning briefing</h1><div class='summary'>" + body + "</div></body></html>")


if __name__ == "__main__":
    os.makedirs("out", exist_ok=True)
    summary = agent.run("Summarise the open tickets for the morning briefing.")
    with open("out/dashboard.html", "w", encoding="utf-8") as f:
        f.write(page(summary))
    print("wrote out/dashboard.html")
