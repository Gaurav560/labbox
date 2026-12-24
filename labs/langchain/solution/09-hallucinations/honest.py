"""A model that invents an answer is worse than no answer. And every answer has a price."""
from langchain.chat_models import init_chat_model
from langchain.messages import HumanMessage, SystemMessage

SYSTEM = "You are Navin, the help desk assistant of the Pimpalgaon Farmers' Cooperative near Nashik. Members grow onions, grapes and tomatoes. Answer in at most three short sentences, in simple words."
FACTS = """Pimpalgaon Farmers' Cooperative, facts valid from 1 November:
- Office: Monday to Saturday, 9:00 to 17:00. Closed on Sundays.
- Today's mandi rates, per quintal: onion Rs 1,850, tomato Rs 1,200, grapes Rs 4,600.
- Cold storage: Rs 2 per crate per day. Bookings of more than 50 crates need the manager's approval.
- Crop loans: up to Rs 50,000 per acre, at 7% a year.
- Co-op rule: no grape harvest for 10 days after any fungicide spray.
"""

# gpt-6-luna, in US dollars per million tokens (OpenAI's price list, December 2026)
INPUT_PER_MILLION = 0.10
OUTPUT_PER_MILLION = 0.50


def honest_prompt() -> str:
    return (SYSTEM + " If the answer is not in the facts below, say \"I don't know\" and suggest calling the co-op"
            " office. Never invent prices, dates or rules.\n\nFacts:\n" + FACTS)


def ask(question: str):
    model = init_chat_model("openai:ai-chat", temperature=0)
    return model.invoke([SystemMessage(honest_prompt()), HumanMessage(question)])


def answer_cost(reply) -> float:
    usage = reply.usage_metadata
    return (usage["input_tokens"] * INPUT_PER_MILLION + usage["output_tokens"] * OUTPUT_PER_MILLION) / 1_000_000
