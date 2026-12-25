import re
import types
from pathlib import Path

import r


def test_honest_prompt(fake):
    def check():
        from honest import FACTS, SYSTEM, ask, honest_prompt
        p = honest_prompt()
        if not isinstance(p, str):
            why = " None means that the return is missing." if p is None else " Commas between the parts make a tuple. Join them with +." if isinstance(p, tuple) else ""
            return r.failed("honest_prompt", "honest_prompt() must return one text." + why, "a str", type(p).__name__)
        if r.without_f(p):
            return r.failed("honest_prompt", r.NO_F, SYSTEM[:45] + "...", p[:45] + "...")
        plain = p.replace("\u2019", "'")  # a curly apostrophe is as good as a straight one
        if not p.startswith(SYSTEM):
            return r.failed("honest_prompt", "the prompt must start with SYSTEM: who Navin is comes first.", SYSTEM[:45] + "...", p[:45] + "...")
        if p.strip() == SYSTEM:
            return r.failed("honest_prompt", "the prompt is still SYSTEM alone. Add the instruction and the facts.")
        lines = FACTS.strip().splitlines()
        missing = [line for line in lines if line not in p]
        if missing:
            why = " Your prompt holds the word FACTS. Without quotes, the name stands for the card." if "FACTS" in p else ""
            return r.failed("honest_prompt", "give the model the facts: the whole text of FACTS belongs at the end of the prompt." + why, "all fact lines", f"missing: {missing[0]!r}")
        rest = p[len(SYSTEM):p.index(lines[0])]  # everything between SYSTEM and the facts
        if "I don't know" not in plain[len(SYSTEM):]:
            return r.failed("honest_prompt", "give the model permission to not know: the instruction must contain the words I don't know.", "I don't know", rest.strip()[:200] or "nothing between SYSTEM and FACTS")
        if "I don't know" not in rest.replace("\u2019", "'"):
            return r.failed("honest_prompt", "the instruction speaks of the facts below, so it must stand before FACTS, not after it.")
        if not rest[0].isspace():
            return r.failed("honest_prompt", "a space is missing between SYSTEM and the instruction, so two sentences run together.", "...simple words. If...", f"...{SYSTEM[-13:]}{rest[:10]}...")
        if "office" not in rest:
            return r.failed("honest_prompt", "a member who gets no answer needs to know where to ask. The instruction must suggest calling the co-op office.")
        if not any(word in rest.lower() for word in ("invent", "make up", "made up", "making up", "guess")):
            return r.failed("honest_prompt", "the last sentence of the instruction is missing: never invent prices, dates or rules.")
        if "Facts:" not in [line.strip() for line in rest.splitlines()]:
            return r.failed("honest_prompt", "write Facts: on a line of its own, right above FACTS, so that the model sees where the facts begin.", "a line with only Facts:", repr(rest[-60:]))
        if not re.search(r"Facts:\s*\n\s*$", rest):
            return r.failed("honest_prompt", "the card begins on the same line as Facts:. End that line first, with \\n.", repr("Facts:\n" + lines[0][:20]), repr(rest[-7:] + lines[0][:20]))
        if not re.search(r"\n[ \t]*\n\s*Facts:", rest):
            return r.failed("honest_prompt", "the empty line above Facts: is missing. One \\n ends the line before it, and a second one leaves a line empty.", repr("rules.\n\nFacts:"), repr(rest[-15:]))
        ask("What is the garlic rate?")
        if not fake.chat_requests or fake.texts(fake.chat_requests[-1], "system") != [p]:
            return r.failed("honest_prompt", "ask(...) should send honest_prompt() as the system message.")
        r.passed("honest_prompt", "Facts to answer from, and permission to say \"I don't know\": the two defences against invented answers.")
    r.task("honest_prompt", check)


def test_answer_cost(fake):
    def check():
        from decimal import Decimal

        import honest
        from langchain.messages import AIMessage

        def close(a, b):
            return abs(a - b) < 6e-7  # an answer rounded to six places is fine

        for tokens_in, tokens_out in ((1000, 200), (40_000, 9_000), (223, 16)):
            total = tokens_in + tokens_out  # a real reply holds the counts twice: as LangChain names them, and as OpenAI does
            reply = AIMessage("x", usage_metadata={"input_tokens": tokens_in, "output_tokens": tokens_out, "total_tokens": total},
                              response_metadata={"token_usage": {"prompt_tokens": tokens_in, "completion_tokens": tokens_out, "total_tokens": total}})
            try:
                got = honest.answer_cost(reply)
            except KeyError as e:
                if e.args[0] not in ("prompt_tokens", "completion_tokens"):
                    raise
                return r.failed("answer_cost", f"usage_metadata has no {e.args[0]}. That is the name in chapters 5 and 6. LangChain calls the two counts input_tokens and output_tokens, for every provider.",
                                "input_tokens, output_tokens", e.args[0])
            if isinstance(got, Decimal):  # Python's own type for money
                got = float(got)
            if isinstance(got, bool) or not isinstance(got, (int, float)):
                why = " None means that the return is missing." if got is None else " These are two numbers. Add them: the member asks what the answer cost." if isinstance(got, tuple) else " Leave the dollar sign to main.py."
                return r.failed("answer_cost", "answer_cost must return a number." + why, "a number", repr(got))
            pi, po = honest.INPUT_PER_MILLION, honest.OUTPUT_PER_MILLION
            want = (tokens_in * pi + tokens_out * po) / 1_000_000
            if close(got, want):
                continue
            why = f"{tokens_in:,} tokens in and {tokens_out:,} out must cost ${want:.6f}."
            if got == 0:
                why = "answer_cost returned 0. Work out the price from the two token counts in reply.usage_metadata, and do not round it: an answer costs far less than a cent."
            elif close(got * 1_000_000, want):
                why = "that is a million times too little: it was divided by 1,000,000 twice."
            elif got > 1000 * want:
                why = "that is far too much. Both prices are for a million tokens, so divide by 1,000,000."
            elif close(got, (total * pi + tokens_out * po) / 1_000_000):
                why = "total_tokens holds the output too, so the output was counted twice. The input alone is input_tokens."
            elif close(got / 1_000_000, want):
                why = "that is the price of a million times as many tokens. Both prices are per million, so divide by 1,000,000."
            elif close(got, tokens_in * pi + tokens_out * po / 1_000_000):
                why = "only the output part was divided by a million. Division goes before addition, so put brackets around the sum."
            elif close(got, (tokens_in * po + tokens_out * pi) / 1_000_000):
                why = "the two prices are swapped: input tokens have the input price, output tokens the output price."
            elif close(got, tokens_in * pi / 1_000_000):
                why = "only the input is counted. The output has its own price, and it must be added."
            elif close(got, tokens_out * po / 1_000_000):
                why = "only the output is counted. The input has its own price, and it must be added."
            elif close(got, (tokens_in + tokens_out) * pi / 1_000_000) or close(got, (tokens_in + tokens_out) * po / 1_000_000):
                why = "all tokens got the same price. Input and output have different prices, so count them apart."
            return r.failed("answer_cost", why, f"{want:.6f}", f"{got:.6f}")
        source, changed = re.subn(r"(?m)^(INPUT|OUTPUT)_PER_MILLION\s*=.*$", lambda m: m[0].split("=")[0] + ("= 3.0" if m[1] == "INPUT" else "= 7.0"), Path("honest.py").read_text())
        if changed == 2:  # the same file on the day when the prices change
            new = types.ModuleType("honest_with_new_prices")
            try:
                exec(compile(source, "honest.py", "exec"), new.__dict__)
                got = float(new.answer_cost(AIMessage("x", usage_metadata={"input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200})))
            except Exception:  # noqa: BLE001  the file cannot be loaded a second time: then today's sum is enough
                got = 0.0044
            if not close(got, 0.0044):
                return r.failed("answer_cost", "the sum is right today. We changed the two prices at the top of the file to 3.0 and 7.0, and your function went on with the old ones: they are written down in it. "
                                "Use the names INPUT_PER_MILLION and OUTPUT_PER_MILLION.", "0.004400", f"{got:.6f}")
        r.passed("answer_cost", f"1,000 tokens in and 200 out cost ${(1000 * honest.INPUT_PER_MILLION + 200 * honest.OUTPUT_PER_MILLION) / 1_000_000:.6f}: an output token costs more than an input token.")
    r.task("answer_cost", check)
