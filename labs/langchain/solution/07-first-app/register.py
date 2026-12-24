"""The clerk's register: a rule in words, examples, or both? Run with  python register.py"""
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app import chat_model

JOB = "Write the member's message as one line for the co-op's register. Answer with the line only."
RULE = JOB + (" It begins with S for storage, R for a rate or L for a loan. Then comes the crop as its first three letters,"
              " then the numbers, with a / between the parts.")
EXAMPLES = [
    ("human", "Please keep 40 crates of onions for 10 days."), ("ai", "S/ONI/40/10"),
    ("human", "What is the rate for tomatoes today?"), ("ai", "R/TOM"),
    ("human", "I want a loan for 3 acres."), ("ai", "L/3"),
]
MESSAGES = ["Can you store 25 crates of grapes for me? For two weeks.",
            "What do onions bring at the market today?",
            "I farm one and a half acres. Can I get a loan?"]


def register_chain(start: list):
    """From a member's message to a line of text: fill the template, ask the model, take the text out of its reply."""
    prompt = ChatPromptTemplate.from_messages([*start, ("human", "{message}")])
    return prompt | chat_model() | StrOutputParser()


if __name__ == "__main__":
    print("the members write", *MESSAGES, sep="\n    ")
    for name, start in [("the rule alone", [("system", RULE)]),
                        ("three examples alone", [("system", JOB), *EXAMPLES]),
                        ("the rule and three examples", [("system", RULE), *EXAMPLES])]:
        lines = register_chain(start).batch([{"message": m} for m in MESSAGES])  # batch: all three messages at once
        print(name, *lines, sep="\n    ")
