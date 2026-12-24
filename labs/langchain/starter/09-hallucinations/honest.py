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
    # TODO (task honest_prompt): Navin must answer from the facts, and be allowed to say that it does not know.
    return SYSTEM


def ask(question: str):
    model = init_chat_model("openai:ai-chat", temperature=0)
    return model.invoke([SystemMessage(honest_prompt()), HumanMessage(question)])


def answer_cost(reply) -> float:
    # TODO (task answer_cost): what did this reply cost, in US dollars?
    return 0.0
