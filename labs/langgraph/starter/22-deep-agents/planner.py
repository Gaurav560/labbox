"""A deep agent that writes the board's monsoon readiness plan: it reads the files, and hands the counting to a helper."""
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from deepagents.middleware.filesystem import FilesystemPermission
from langchain.chat_models import init_chat_model

from analysis import count_complaints

PLANNER = ("It is May 2026. You prepare the Ujjwal Nagar Water Board's monsoon readiness plan. Read /pipes.csv and "
           "/crews.md. You may not read /complaints_2025.csv: ask the data-analyst, in one short sentence, for the "
           "complaints by street and kind. Write the plan to /plan.md: the streets that need work before June, why (with "
           "numbers and pipe ages), which crew, and in what order. At most 250 words, with commas instead of long dashes.")
NO_RAW_DATA = [FilesystemPermission(operations=["read"], paths=["/complaints_2025.csv"], mode="deny")]
ANALYST = {
    "name": "data-analyst",
    "description": "Answers questions about complaints_2025.csv with exact counts by street, kind and month.",
    "system_prompt": ("You answer questions about the board's complaints with the count_complaints tool. One call without "
                      "filters counts every street and kind at once. Report exact numbers."),
    # TODO (task analyst_subagent): the analyst has no tool that can count. Give it the exact one from analysis.py.
}


def model():
    return init_chat_model("openai:ai-chat", temperature=0)


def build_agent(root: str = "data"):
    # TODO (task deep_agent): the planner has nobody to give work to, and what it writes never reaches the disk.
    #   Give it the analyst as a helper, and the folder `root` as its files, with nothing outside that folder in reach.
    return create_deep_agent(model=model(), system_prompt=PLANNER, permissions=NO_RAW_DATA)
