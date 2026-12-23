"""The first call to a language model, through the LabBox gateway. Run it with: python gateway.py"""
import os

from openai import OpenAI

MODEL = "ai-chat"  # the gateway's name for the model (gpt-6-luna here); the gateway holds the real key
USD_PER_MILLION_IN = 0.10  # gpt-6-luna, per 1,000,000 input tokens (OpenAI's price list, December 2026)
USD_PER_MILLION_OUT = 0.50  # per 1,000,000 output tokens
RS_PER_USD = 88.0  # the rate in Deccan Shield's finance sheet this month
SYSTEM = "You help motor insurance adjusters at Deccan Shield Insurance in Pune. Answer in at most two short sentences."


def client():
    """An OpenAI client pointed at the gateway; LabBox sets both variables in your machine."""
    return OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"], timeout=60, max_retries=2)


def ask(question, openai=None):
    """(answer text, usage) for one question, with SYSTEM as the system message."""
    # TODO (task ask_model): ask the model, and return the text of its answer together with the usage.
    # When nobody passes a client as `openai`, make one with client(). The model gets two messages: the rules in SYSTEM,
    # then the question. Ask for its most likely words, so the same question gives nearly the same answer each time.
    return "", None


def cost_rs(usage):
    """What one call cost in rupees: input tokens at the input price, output tokens at the output price."""
    # TODO (task call_cost): the cost of this one call in rupees. The three numbers you need are at the top of the file.
    # Do not round here: one call costs less than one paisa.
    return 0.0


def monthly_rs(usage, calls_per_day, days=30):
    """The cost of calls_per_day such calls every day for `days` days, in rupees, rounded to 2 places."""
    # TODO (task call_cost): the cost of all the calls in this period. This is the place to round.
    return 0.0


if __name__ == "__main__":
    answer, usage = ask("What is a deductible in motor insurance?")
    print(answer)
    print(f"tokens: {usage.prompt_tokens} in, {usage.completion_tokens} out")
    print(f"this call: Rs {cost_rs(usage):.4f}")
    print(f"80 such calls a day for 30 days: Rs {monthly_rs(usage, 80)}")
