from decimal import Decimal
from types import SimpleNamespace

import r
from fake_openai import Reply
from openai import OpenAI


def test_ask_model(fake):
    def check():
        import gateway
        fake.script = lambda b: Reply("A deductible is the part of a claim the customer pays.", usage=(42, 8))
        try:
            result = gateway.ask("What is a deductible?")
        except Exception as e:
            if "/v1/responses" in str(e):
                raise r.Told("the gateway does not know this call. It offers the one of the worked example: openai.chat.completions.create(...) with a list of messages.") from e
            raise
        if not fake.chat_requests:
            return r.failed("ask_model", "ask() did not call the model. Use openai.chat.completions.create(...) with the client.")
        req = fake.chat_requests[-1]
        if req.get("model") != "ai-chat":
            return r.failed("ask_model", "Send model=MODEL (\"ai-chat\"): the gateway knows the model by that name.", "ai-chat", req.get("model"))
        if req.get("temperature") != 0:
            return r.failed("ask_model", "Pass temperature=0, so the same question gives nearly the same answer each time while you build.", 0, req.get("temperature"))
        roles = [m.get("role") for m in req.get("messages", [])]
        if roles != ["system", "user"]:
            return r.failed("ask_model", "Two messages: SYSTEM as the system message, then the question as the user message.",
                            ["system", "user"], roles)
        if fake.texts(req, "system") != [gateway.SYSTEM]:
            return r.failed("ask_model", "The two messages are there, but the system message has another text than SYSTEM.", gateway.SYSTEM, " ".join(fake.texts(req, "system")))
        if fake.texts(req, "user") != ["What is a deductible?"]:
            return r.failed("ask_model", "The user message is the question exactly as it came in, without a word more.", "What is a deductible?", " ".join(fake.texts(req, "user")))
        if not isinstance(result, (tuple, list)) or len(result) != 2:
            return r.failed("ask_model", "ask() must give back two things: the text of the answer, and the usage with the token counts.",
                            "(the answer's text, the usage)", repr(result)[:200])
        answer, usage = result
        if answer != "A deductible is the part of a claim the customer pays." or getattr(usage, "prompt_tokens", None) != 42:
            why = ""
            if isinstance(usage, str):
                why = " Yours come in the other order: first the text, then the usage."
            elif isinstance(usage, dict):
                why = " Your usage is a dict. The object itself is wanted, because the next functions read usage.prompt_tokens from it."
            elif isinstance(usage, int):
                why = " Your second value is only a number. The whole usage is wanted, because tokens in and tokens out have different prices."
            elif hasattr(answer, "content"):
                why = " Your first value is the message object. Its text is in .content."
            return r.failed("ask_model", "Return completion.choices[0].message.content and completion.usage." + why,
                            "the answer and the usage", repr(result)[:200])
        gateway.ask("And an excess?", OpenAI(base_url=fake.base_url, api_key="the-client-that-was-passed"))
        if not fake.headers[-1].get("authorization", "").endswith("the-client-that-was-passed"):
            return r.failed("ask_model", "When somebody passes a client as `openai`, ask() must use that one. Only when nobody passes one, make it with client().")
        r.passed("ask_model", "One request through the gateway: your code never saw an API key, and every token was counted.")
    r.task("ask_model", check)


def test_call_cost():
    def check():
        import gateway
        pin, pout, rate = gateway.USD_PER_MILLION_IN, gateway.USD_PER_MILLION_OUT, gateway.RS_PER_USD
        u = SimpleNamespace(prompt_tokens=1000, completion_tokens=500)
        usd = (1000 * pin + 500 * pout) / 1e6
        want = usd * rate
        got = gateway.cost_rs(u)
        if not isinstance(got, (int, float, Decimal)):
            return r.failed("call_cost", "cost_rs must return a number, the rupees of one call.", round(want, 4), got)
        got = float(got)
        if abs(got - want) > 1e-9:
            about = f"1000 tokens in at ${pin:.2f} per million and 500 out at ${pout:.2f} per million is ${usd:.5f}, times {rate:g} is Rs {want:.4f}."
            if abs(got - (1000 * pout + 500 * pin) / 1e6 * rate) < 1e-9:
                about = "The prices are swapped: input tokens cost USD_PER_MILLION_IN, output tokens USD_PER_MILLION_OUT."
            elif abs(got - usd) < 1e-9:
                about = "That is the cost in dollars. Deccan Shield thinks in rupees: RS_PER_USD is the rate."
            elif abs(got - want * 1e6) < 1e-3 or abs(got - (1000 * pin + 500 * pout / 1e6) * rate) < 1e-6 or abs(got - (1000 * pin / 1e6 + 500 * pout) * rate) < 1e-6:
                about = "The prices are for a million tokens, so the whole sum must be divided by 1,000,000. Without round brackets, only the last part is divided."
            elif abs(got - want * 1000) < 1e-6:
                about = "That is a thousand times too much: the prices are for 1,000,000 tokens, not for 1,000."
            elif abs(got - 1500 * pin / 1e6 * rate) < 1e-9 or abs(got - 1500 * pout / 1e6 * rate) < 1e-9:
                about = "All tokens have the same price in your function. Tokens in cost USD_PER_MILLION_IN, tokens out USD_PER_MILLION_OUT."
            elif abs(got - 500 * pout / 1e6 * rate) < 1e-9 or abs(got - 1000 * pin / 1e6 * rate) < 1e-9:
                about = "Only one half of the tokens is in your sum. A call pays for the tokens in and for the tokens out."
            elif abs(got - usd / rate) < 1e-9:
                about = f"One dollar is {rate:g} rupees, so the price in rupees is {rate:g} times as large as in dollars, and not that much smaller."
            elif got in (round(want, 2), round(want, 3)):
                about = "cost_rs rounds. One call costs so little that rounding here spoils the monthly total: round only in monthly_rs."
            return r.failed("call_cost", about, round(want, 4), got)
        month = round(want * 80 * 30, 2)
        m = gateway.monthly_rs(u, 80)
        m = float(m) if isinstance(m, Decimal) else m
        if m != month:
            about = f"80 calls a day for 30 days at Rs {want:.4f} each is Rs {month:.2f}, rounded to 2 places."
            if isinstance(m, float) and abs(m - month) < 0.01:
                about = f"Round the monthly total to 2 places: Rs {month:.2f}."
            elif isinstance(m, str):
                about = "monthly_rs gives back a number, not a text with a number in it: round(..., 2)."
            elif isinstance(m, (int, float)) and any(abs(m - round(want, places) * 80 * 30) < 0.01 for places in (1, 2, 3)):
                about = "The price of one call was rounded before you multiplied it, and 2,400 calls make a large mistake out of a small one. Round only at the end."
            elif m == round(month):
                about = f"Rupees have two decimal places: Rs {month:.2f}, and not Rs {m}."
            elif isinstance(m, (int, float)) and abs(m - want * (80 + 30)) < 0.01:
                about = "80 calls on each of 30 days are 80 * 30 calls, and not 80 + 30."
            return r.failed("call_cost", about, month, m)
        week, w = round(want * 10 * 7, 2), float(gateway.monthly_rs(u, 10, days=7))
        if w != week:
            about = f"Use the days argument too: 10 calls a day for 7 days is Rs {week:.2f}."
            if abs(w - week) < 0.01:
                about = f"Round the total to 2 places: 10 calls a day for 7 days is Rs {week:.2f}, not {w}."
            return r.failed("call_cost", about, week, w)
        r.passed("call_cost", "Now every model call has a price in rupees, the language Deccan Shield's budget is written in.")
    r.task("call_cost", check)
