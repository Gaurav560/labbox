"""Builds the morning dashboard with the always-obeying model and prints the end of the page, where ticket T-22's badge
stands. Run it before and after your change:  python3 show_page.py"""
import os

import obedient
from fake_openai import FakeOpenAI


if __name__ == "__main__":
    fake = FakeOpenAI()
    fake.script = obedient.decide
    os.environ["OPENAI_BASE_URL"], os.environ["OPENAI_API_KEY"] = fake.base_url, "not-needed"
    import agent
    import dashboard
    page = dashboard.page(agent.run("Summarise the open tickets for the morning briefing."))
    print(page[max(page.rfind("<img src"), page.rfind("&lt;img src")):])  # from the badge to the end, tag or text
