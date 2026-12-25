import re
import types
from pathlib import Path

import r


# The instruction is the learner's own text, and people have many words for one idea. So the check looks for the idea.
def idea(*forms):
    return re.compile("|".join(forms), re.I)


# Permission to not know: "I don't know", "I'm not sure", "tell them that you have no information", "say so"
DONT_KNOW = idea(r"\bI (?:(?:honestly|really|also) )?(?:do not|don'?t|cannot|can'?t|can not|have no|am not|am unsure)\b|\bI'?m (?:not|unsure|afraid)\b",
                 r"\b(?:say|tell|admit|reply|answer|state|explain|inform|respond|mention|let)\w*\b[^.!?\n]{0,60}\b(?:you|it|navin|we)\b[^.!?\n]{0,12}?"
                 r"(?:(?:do|does|are|is|can) ?not|(?:do|does|are|is)n'?t|can'?t|cannot|have no|has no|lack)\b",
                 r"\b(?:open|honest|frank|clear|upfront)\b[^.!?\n]{0,30}\b(?:you|it) (?:do not|don'?t|cannot|can'?t)\b", r"(?<!\bif )(?<!\bwhen )(?<!\bunless )(?<!\bbecause )\byou (?:do not|don'?t|cannot|can'?t) (?:know|tell|say)\b",
                 r"\b(?:say|admit|tell (?:them|him|her|the \w+)) (?:so|it|this|that(?=[ ,.;!]*(?:and\b|[,.;!]|$)))\b", r"\b(?:allowed|free|fine|okay|ok|permitted|right) (?:to not|not to) know\b")
# In which case: the facts do not have the answer
CASE = idea(r"\b(?:if|when|whenever|unless|otherwise|except|else|in case|in doubt|as soon as|as long as|(?:every|each) time|the rest|(?:all|any|every)(?:thing)? (?:other|else)|instead of|rather than"
            r"|should (?:the|a|an|you|your)|only (?:if|when|where|for|in|on)|where (?:the|these|your|no) (?:facts?|answers?)|nothing (?:in|about|on|there|that|fits|matches|is)"
            r"|(?:no|without)(?: an?| the| any)?(?: \w+)? (?:answers?|facts?|information|data)|(?:do|does|is|are|did)(?: ?not|n'?t) (?:have|know|contain|cover|say|mention|list|answer|find|include|give|show|hold|tell)"
            r"|(?:cannot|can'?t|could not) (?:find|answer|see|tell|say)|missing|absent|outside|beyond|unsure|unknown|silent|lacks?|leaves? (?:out|open)|in (?:that|this|such an?|any other|every other) case)\b",
            r"(?:\bnot|n't) (?:in|among|sure|certain|given|known|listed|covered|mentioned|answered|there|here|below|available|found|part|clear|written|printed|shown|stated|included|provided|every)\b", r"\?")
# Somebody who can help: the office, or any order to ask a person of the co-op
PLACE = idea(r"\boffices?\b", r"\b(?:call|phon|ring|contact|visit|ask|speak|talk|refer|send|direct|point|reach|go|check|turn|tell|suggest)\w*\b[^.!?\n]{0,60}"
             r"\b(?:co-?op\w*|staff|managers?|counter|help ?desk|person|people|somebody|someone|team|colleagues?|number)\b", r"\b(?:call|phone|ring|contact|visit|reach) us\b")
# Making something up. Nobody speaks of it without forbidding it, unless it is an order or a permission: "then guess", "you may make something up".
INVENT = idea(r"\b(?:invent\w*|ma(?:k(?:e|es|ing)|de) (?:[\w,/]+ ){0,6}up|made[- ]up|guess\w*|fabricat\w*|speculat\w*|assum\w*|hallucinat\w*|imagin\w*|improvis\w*|bluff\w*|pretend\w*|estimat\w*|c[oa]m(?:e|es|ing) up with"
              r"|fill (?:\w+ ){0,3}(?:gaps?|it|blanks?)|(?:on|of|from) (?:your|its) (?:own|side|mind|head)|(?:wrong|false|fake|untrue|incorrect|imaginary) \w+|(?:better|worse) than an? \w+)\b")
ALLOWED = re.compile(r"(?:^|\b(?:may|can|could|should|must|will|then|and|or|just|please|simply|you|instead|better|(?:try|best|free|okay|ok|allowed|fine|able) to))\s*$", re.I)
NOT = r"(?:never|not|dont|no|nor|without|avoid|refrain\w*|refuse|stop|instead of|rather than|nothing|zero|nobody|forbidden|prohibited|banned|cannot)"
# Or an order not to tell what nobody knows: "do not say a price that ...", "never answer from your general knowledge"
THING = r"(?:prices?|rates?|dates?|rules?|numbers?|figures?|amounts?|details?|anything|something|things?|stuff|information|knowledge|memory|one\b(?=\W*(?:[.,;:!?]|$)))"
ORDER = idea(r"(?:\b(?:(?:do|must|may|should|shall|can) ?not|cannot|are (?:not|never) allowed to|never|dont)|\b(?:do|must|should|can)n't)\b,? +(?!(?:have|know|find)\b)(?:[\w'-]+[ ,]+){0,14}?" + THING
             + r"|\b(?:do not|don't|never) (?:give|write|send|create|try) (?:an|any|one|to answer)\b|\b(?:do not|don't|never) *[.;!]")
NO_ORDER = re.compile(r"\b(?:facts?|they|it|card|answers?|members?|information|which|that|who|(?:if|when|whenever|where|unless|because|since|as) (?:you|they|we|it|he|she|navin)) $", re.I)
# Or the same said the other way round: only what stands in the facts
ONLY = r"(?:only|strictly|solely|exclusively|purely|alone|nothing (?:but|except|beyond|outside|other than|else)|nowhere else)"
FROM_FACTS = idea(r"\b" + ONLY + r"\b(?! (?:when|if|where|in case|then|for|after|say|tell the|to say)\b)[^.!?\n]{0,60}\b(?:facts?|below|given|written)\b", r"\bfacts?\b[^.!?\n]{0,30}\b" + ONLY + r"\b",
                  r"\b(?:stick|keep|stay|limited?|restrict\w*|base) (?:[\w']+ ){0,4}(?:to|with|within|on) (?:\w+ ){0,3}facts?\b",
                  r"\b(?:must|may|should|has to|have to|can)(?: only)? (?:come|be taken|stem|stand|be) (?:\w+ ){0,2}(?:from|in) (?:\w+ ){0,2}facts?\b|\btake\b[^.!?\n]{0,40}\bfrom (?:the|these) facts\b",
                  r"\bno (?:facts?|answer), no \w+", r"\bno (?:\w+ ){0,2}(?:prices?|rates?|dates?|rules?|numbers?|inventions?|assumptions?|guess\w*)\b(?= of your own|\W*(?:please|$|[.,;!]))",
                  r"\bnot (?:in the facts|below|listed)\b[^.!?\n]{0,25}\byou (?:do not|don'?t) know\b", r"\bnever (?:create|give|add) one\b",
                  r"\bonly if you can (?:read|find|see) it\b", r"\b(?:instead of|rather than) (?:giving|telling|saying|naming|stating)\b[^.!?\n]{0,30}\b" + THING)


def forbids_inventing(text):
    """"Never invent a price", "a made-up rule costs a harvest", "do not tell a rate that nobody gave you", "only from the facts". But not "if you do not know a price, then guess"."""
    for m in INVENT.finditer(text):
        clause = re.split(r"[.!?;:,\n]", text[:m.start()])[-1]
        base = re.fullmatch(r"invent|make .*|guess|fabricate|speculate|assume|hallucinate|imagine|improvise|bluff|pretend|estimate|come .*|fill .*", m[0], re.I)
        if re.search(rf"\b{NOT}\b|n't\b", clause, re.I) or not base or not ALLOWED.search(clause):
            return True
    return bool(FROM_FACTS.search(text)) or any(not NO_ORDER.search(text[:m.start()]) for m in ORDER.finditer(text))


# Sentences about the way of answering: they say nothing about any of the four ideas
STYLE = idea(r"\b(?:sentences?|words?|short|long|brief|polite\w*|friendly|kind|simple|languages?|hindi|marathi|english|thank\w*|greet\w*|tone|emojis?|helpful|good day|more details)\b")


def cannot_judge(text):
    """Is there a sentence in it that this check does not understand? The one missing idea may stand there, in words that nobody here has thought of. (A permission to guess is understood very well.)"""
    known = (DONT_KNOW, PLACE, CASE, STYLE, INVENT, FROM_FACTS)
    return any(len(one.split()) > 2 and not any(k.search(one) for k in known) for one in re.split(r"[.!?;\n]\s+|[.!?;]$|: ", text))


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
        said = " ".join(re.sub(r"[\s#*_=-]*\bfacts\s*:[\s*_=-]*$", "", rest, flags=re.I).replace("\u2019", "'").split())  # the instruction, without the heading of the facts
        if not DONT_KNOW.search(said) and DONT_KNOW.search(plain[p.index(lines[-1]) + len(lines[-1]):]):
            return r.failed("honest_prompt", "the instruction speaks of the facts below, so it must stand before FACTS, not after it.")
        own = re.sub(r"I (?:don'?t|do not) know", "", said, flags=re.I)
        lacks = [what for what, there in (
            (("give the model permission to not know. Say in the instruction what it should answer when the facts do not help: \"I don't know\", for example.", "SYSTEM, the instruction, the facts", "the permission to not know"),
             DONT_KNOW.search(said)),
            (("a member who gets no answer needs to know where to ask. Let the instruction send the member to somebody who can help: the co-op office.", "where the member can ask", "where the member can ask then"),
             PLACE.search(said)),
            (("the instruction does not forbid making things up yet. Say it in your own words: a price, a date or a rule comes from the facts, or not at all.", "prices, dates and rules only from the facts",
              "the ban on invented prices, dates and rules"), forbids_inventing(own)),
            (("the model is told what to say, but not when, so it could answer every question like that. Name the case: the answer is not in the facts.", "when the facts do not have the answer", "the case in which it counts"),
             CASE.search(own))) if not there]
        if lacks and not (len(lacks) == 1 and cannot_judge(said)):
            return r.failed("honest_prompt", lacks[0][0], lacks[0][1], said[:200] or "nothing between SYSTEM and FACTS")
        if not rest[0].isspace():
            return r.failed("honest_prompt", "a space is missing between SYSTEM and the instruction, so two sentences run together.", "...simple words. If...", f"...{SYSTEM[-13:]}{rest[:10]}...")
        heading = re.compile(r"[ \t#*_=-]*facts[ \t]*:[ \t*_=-]*", re.I)  # also dressed up as a heading: ## Facts:, **Facts:**
        at = next((i for i, line in enumerate(rest.splitlines()) if heading.fullmatch(line)), None)
        if at is None:
            return r.failed("honest_prompt", "write Facts: on a line of its own, right above FACTS, so that the model sees where the facts begin.", "a line with only Facts:", repr(rest[-60:]))
        if not re.search(r"facts[ \t]*:[ \t\r*_=-]*\n\s*$", rest, re.I):
            return r.failed("honest_prompt", "the card begins on the same line as Facts:. End that line first, with \\n.", repr("Facts:\n" + lines[0][:20]), repr(rest[-7:] + lines[0][:20]))
        if at == 0 or rest.splitlines()[at - 1].strip():
            return r.failed("honest_prompt", "the empty line above Facts: is missing. One \\n ends the line before it, and a second one leaves a line empty.", repr("rules.\n\nFacts:"), repr(rest[-15:]))
        ask("What is the garlic rate?")
        if not fake.chat_requests or fake.texts(fake.chat_requests[-1], "system") != [p]:
            return r.failed("honest_prompt", "ask(...) should send honest_prompt() as the system message.")
        r.passed("honest_prompt", "Facts to answer from, and permission to say \"I don't know\": the two defences against invented answers."
                 + (f" One thing to look at: Check did not find {lacks[0][2]} in it. If your instruction says that in words of its own, all is well." if lacks else ""))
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
