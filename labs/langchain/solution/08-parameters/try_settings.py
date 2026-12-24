"""Chapter 8: what a setting does, seen on the real model. There is nothing to change here. Run one experiment at a time:
  python try_settings.py temperature
  python try_settings.py cut
  python try_settings.py reasoning"""
import sys
import time

from langchain.chat_models import init_chat_model

SLOGAN = "Write a slogan of at most six words for the co-op's onion stall. Answer with the slogan only."
WHY = "Why do onion prices rise in the monsoon?"
BILL = ("A member stores 37 crates from 14 March to 9 June and takes 12 of them out on 2 May. The co-op charges Rs 2 per"
        " crate per day. How much does he pay in all?")
AMOUNT_ONLY = " Answer with the amount only."
STEP_BY_STEP = " Work it out step by step. Write the amount alone in the last line."


def ask(question: str, **settings):
    return init_chat_model("openai:ai-chat", **settings).invoke(question)


def temperature():
    for settings in ({"temperature": 0}, {"temperature": 1}, {"temperature": 1, "top_p": 0.1}):
        print(settings)
        for _ in range(5):
            print("   ", ask(SLOGAN, **settings).content.strip())


def cut():
    reply = ask(WHY, temperature=0, max_tokens=20)
    print(reply.content)
    print("\nfinish_reason:", reply.response_metadata["finish_reason"])


def reasoning():
    for effort, how in (("none", AMOUNT_ONLY), ("low", AMOUNT_ONLY), ("medium", AMOUNT_ONLY), ("none", STEP_BY_STEP)):
        start = time.perf_counter()
        reply = ask(BILL + how, reasoning_effort=effort)
        seconds, tokens = time.perf_counter() - start, reply.usage_metadata["output_tokens"]
        amount = reply.content.splitlines()[-1]  # the last line; without the steps it is the only one
        print(f"{effort:7} {amount:12} {tokens:4} tokens out, {seconds:.1f} seconds{'  <- step by step' if how == STEP_BY_STEP else ''}")


experiments = {"temperature": temperature, "cut": cut, "reasoning": reasoning}
if len(sys.argv) != 2 or sys.argv[1] not in experiments:
    sys.exit(__doc__)
experiments[sys.argv[1]]()
