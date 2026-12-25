import json
import re

import r
from fake_openai import Reply

QUESTION = "My number is 98220. Will someone be here tomorrow morning?"
STATUS = "T-4471: crew assigned; East zone crew 2; Wednesday 8:00 to 11:00"


def _parts(fake, body) -> list[str]:
    """The texts that reached the model in one request. It does not matter which message holds what: the model reads all of them. An AIMessage and a ToolMessage say by their kind what they hold."""
    kind = {"assistant": "(AIMessage) ", "tool": "(ToolMessage) "}
    return [kind.get(m["role"], "") + text for m in body["messages"] for text in fake.texts({"messages": [m]}, m["role"])]


# What stands above the two texts are the learner's own words, and people have many for one thing. So the check looks for the family of a word:
# the text that the tools gave ("facts", "ticket data", "what we know"), or the one that Harsh wrote ("draft", "his reply", "sentences to check").
GIVEN = re.compile(r"tool|result|\bfacts?\b|\bdata|ticket|sourc|record|look(ed|s|ing)? ?up|referen|context|evidence|truth|\btrue\b|\bknow|system|status|\binfo|allowed|found|return|report|rely|original|against|proof|basis")
WRITTEN = re.compile(r"\ban[sw]+er|\bans\b|repl(y|ie)|respon[sd]|draft|messag|harsh|letter|claim|statement|sentence|candidate|\bsen[dt]\b|\bwr[io]t|assistant|citizen|generated"
                     r"|\bto (be )?(check|label|judge|verif|review)|\b(check|label|judge|verify|review) (this|it|the following)\b")
NAMES_IT = re.compile(r"\b(an[sw]+er|ans|reply|response|draft|message|letter|claims?|statement|candidate|harsh(?=\W*$)|harsh('s)?( \w+)? (said|says|wrote|answered|replied))\b(?! (may|must|should|can|has to|is allowed))")
BY_HARSH = re.compile(r"an[sw]+er|\brepl(y|ie)|draft|respons|harsh")
EMPTY_WORDS = re.compile(r"\b(the|an?|this|these|that|here|is|are|and|of|two|both|texts?|first|second|next|another|other|one|input|part|block|section|paragraph|string|content|number|no|compare|please|kindly|"
                         r"following|follows|below|above|start|begin|end|hello|hi|dear|\w)\b|[\W\d_]")


def _line(above: str) -> str:
    """The words right above a text: the last line, or sentence, with letters in it. A closing tag belongs to the text before."""
    return next((line for line in reversed(re.split(r"[.!?\n]", re.sub(r"</[^>]*>", "", above))) if sum(c.isalpha() for c in line) > 2), "")


def _headings(parts: list[str], check: str, sentences: list[str], first: str) -> tuple[str, str]:
    """(what is wrong with the words above the two texts, or a remark about them) for one request; first is the first sentence of the answer in it."""
    above, place = {}, {}
    for text in (STATUS, first):  # what stands in front of each text, in its own message
        place[text] = next(i for i, part in enumerate(parts) if text in part)
        before = parts[place[text]].split(text)[0]
        for other in (check, STATUS, *sentences):
            before = before.split(other)[-1] if other.rstrip(".!") != text else before
        above[text] = before.lower()
    given, written = above[STATUS], above[first]
    nothing = "The model gets two texts, and nothing says which one is the answer and which one the tools gave. Write above each of them what it is."
    if not _line(given) or not _line(written):
        told = "\n\n".join(parts).replace(check, "")
        opening = told[:min(told.index(STATUS), told.index(first))].lower()
        between = told[min(told.index(STATUS), told.index(first)):max(told.index(STATUS), told.index(first))]
        one, other = GIVEN.search(opening), BY_HARSH.search(opening)
        if one and other and (one.start() < other.start()) == (told.index(STATUS) < told.index(first)) and re.search(r"\n\s*\n|\n\W*[-=*#_~\"'`<>\d]", between):
            return "", ""  # "Here are the tool results first, and the answer after the line": one sentence for both
        last = next(s.rstrip(".!") for s in reversed(sentences) if s.rstrip(".!") in told)
        if GIVEN.search(told.split(STATUS)[-1].split("\n")[0].split(first)[0].lower()) and WRITTEN.search(told.split(last)[-1].split("\n")[0].lower()):
            return "", ""  # the words stand behind the texts: "... (from the tools)", "... (the answer)"
        if place[STATUS] != place[first] and (GIVEN.search(given) if _line(given) else WRITTEN.search(written)):
            which = "the answer" if _line(given) else "the text from the tools"
            return "", f" One thing to improve: nothing stands right above {which}. The model can work out what it is, because the other text has a heading. With a heading of its own, it need not."
        if _line(given) and GIVEN.search(given) or _line(written) and WRITTEN.search(written):
            bare = "the answer" if _line(given) else "the text from the tools"
            return f"One of the two texts has words above it that say what it is. {bare[0].upper() + bare[1:]} has none, so the model cannot tell where it begins and what it is. Write that above it too.", ""
        return nothing, ""
    if GIVEN.search(_line(written)) and not WRITTEN.search(_line(written)) and NAMES_IT.search(_line(given)) and not GIVEN.search(_line(given)):
        return "The two headings have changed places: the answer stands under the one for the tool results.", ""
    if EMPTY_WORDS.sub("", _line(given)) == EMPTY_WORDS.sub("", _line(written)) != "":
        return "Both texts stand under the same words, so the model cannot tell which one is the answer and which one the tools gave.", ""
    if GIVEN.search(given) or WRITTEN.search(written):
        return "", ""
    if all(len(EMPTY_WORDS.sub("", _line(words))) < 3 for words in (given, written)):
        return nothing, ""
    return "", " One thing to look at: Check does not know the words above your two texts. They should say which one is the answer and which one the tools gave. If yours do, all is well."


def _what_the_model_got(fake, bodies, check: str, sentences: list[str]) -> tuple[str, str]:
    """(the reason why the model cannot do its work, or a remark): CHECK and both texts have to reach it, each text with words
    that say what it is. One call for the whole answer is the usual way, one call for each sentence is right too."""
    asked = [_parts(fake, body) for body in bodies]
    if not any(check in part for parts in asked for part in parts):
        return "The model did not get the instructions in CHECK.", ""
    lost = [name for name, wanted in (("the tool results", [STATUS]), ("the answer", [s.rstrip(".!") for s in sentences]))
            if not all(any(text in part for parts in asked for part in parts) for text in wanted)]
    if lost:
        return f"The model compares two texts, and {' and '.join(lost)} did not reach it.", ""
    whole = [parts for parts in asked if any(check in part for part in parts) and any(STATUS in part for part in parts)]
    alone = [s for s in sentences if not any(s.rstrip(".!") in part for parts in whole for part in parts)]
    if alone:
        return f'The model cannot compare this sentence with anything: "{alone[0]}" Every call that labels a sentence has to carry CHECK and the tool results too.', ""
    remark = ""
    for parts in whole:
        first = next((s.rstrip(".!") for s in sentences if any(s.rstrip(".!") in part for part in parts)), None)
        if first is not None:
            wrong, said = _headings(parts, check, sentences, first)
            if wrong:
                return wrong, ""
            remark = remark or said
    return "", remark


def test_check_claims(fake):
    def check():
        import reflection
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        verdict = []

        def script(body):  # labels for the sentences in this request, in whichever way the form was asked for: a schema, or a tool
            told = "\n".join(_parts(fake, body))
            labels = {"sentences": [{"text": t, "kind": k} for t, k in verdict if t.rstrip(".!") in told]}
            return Reply.tool(fake.tool_names(body)[0], labels) if body.get("tools") else Reply(json.dumps(labels))
        fake.script = script
        crew, back, dark, help_ = ("The crew visits Wednesday 8:00 to 11:00.", "Your water will be back tomorrow.",
                                   "Please keep some water in a bucket.", "Happy to help!")
        unknown = "I do not know when the water will be back."
        for sentences, want, why in [
            ([(crew, "from_tools"), (back, "new_claim"), (help_, "courtesy")], [back],
             "The model labelled three sentences, one of them new_claim. check should return a list with the text of that sentence, and nothing else."),
            ([(crew, "from_tools"), (unknown, "unknown"), (help_, "courtesy")], [],
             "No sentence was labelled new_claim. An honest \"I do not know\" and a friendly closing are fine, so there is no problem: an empty list."),
            ([(back, "new_claim"), (unknown, "unknown"), (dark, "new_claim")], [back, dark],
             "Two sentences were labelled new_claim. The list should have both, in the order of the answer."),
        ]:
            verdict[:] = sentences
            asked = len(fake.chat_requests)
            try:
                got = reflection.check(" ".join(t for t, _ in sentences), STATUS)
            except AttributeError as e:
                if "AIMessage" in str(e):
                    return r.failed("check_claims", "The model answered with an ordinary message, and a message has no sentences. Give the model the form of its answer: "
                                    f"structured output with the class Verdict. ({type(e).__name__}: {e})")
                if "tuple" in str(e):
                    return r.failed("check_claims", "The model's answer is one object of the class Verdict, not a list. The list is in its field sentences.")
                raise
            bodies = fake.chat_requests[asked:]
            if not bodies:
                return r.failed("check_claims", "check did not ask the model. The model has to label the sentences first.", "one call to the model", "no call")
            body = bodies[-1]
            if (body.get("response_format") or {}).get("type") != "json_schema" and not body.get("tools"):
                return r.failed("check_claims", "The model was asked for plain text. Give it the form of its answer: structured output with the class Verdict.")
            why_not, remark = _what_the_model_got(fake, bodies, reflection.CHECK, [t for t, _ in sentences])
            if why_not:
                return r.failed("check_claims", why_not, "CHECK, the tool results and the answer, each text with a heading",
                                "\n".join(_parts(fake, body)).replace(reflection.CHECK, "(CHECK)") or "nothing")
            if got is None:
                return r.failed("check_claims", "The model labelled the sentences, and check returned nothing. Return the list.", want, got)
            if got != want:
                if isinstance(got, list) and got and not all(isinstance(g, str) for g in got):
                    why = "The list should hold the texts of the sentences, not the whole Sentence objects."
                return r.failed("check_claims", why, want, got)
        r.passed("check_claims", "The model labels each sentence; Python decides what counts as a problem." + remark)
    r.task("check_claims", check)


def _not_a_command(got, way: str) -> str:
    """Why check_answer did not give LangGraph a Command that says where to go, or ""."""
    if got is None:
        return f"check_answer returned nothing {way}. Every one of the three ways needs its return."
    if isinstance(got, str):
        return f"check_answer returned a text {way}. It has to give two things, where to go next and what changes in the state. A Command carries both, as goto and update."
    if not hasattr(got, "goto"):
        return f"check_answer returned only an update {way}, and nothing says where to go next. A Command carries both, as goto and update."
    if not got.goto:
        return f"The Command has no goto {way}. Without it the run simply ends there."
    return ""


def _update(command) -> dict:
    """LangGraph takes a dictionary, or a list of pairs."""
    return dict(command.update or {})


def test_revise_or_finish(fake, monkeypatch):
    def check():
        from langchain.messages import AIMessage, HumanMessage, ToolMessage
        from langgraph.errors import GraphRecursionError
        from langgraph.graph import END
        import reflection
        claim = "Your water will be back tomorrow."
        problems = []
        monkeypatch.setattr(reflection, "check", lambda answer, tool_results: list(problems))
        monkeypatch.setattr(reflection, "MAX_ROUNDS", 2)
        history = [HumanMessage(QUESTION), AIMessage("", tool_calls=[{"name": "ticket_status", "args": {"ticket_id": "T-4471"}, "id": "c1"}]),
                   ToolMessage(STATUS, tool_call_id="c1"), AIMessage(claim)]
        name = "revise_or_finish"

        def ask(rounds, found, module=reflection):
            """(what is wrong with the form of the answer, where to, the update) for one check."""
            problems[:] = found
            command = module.check_answer(r.state(module.check_answer, messages=list(history), **({} if rounds is None else {"rounds": rounds})))
            wrong = _not_a_command(command, f"at check {(rounds or 0) + 1}, {'with a problem' if found else 'without a problem'}")
            return (wrong, None, {}) if wrong else ("", r.way(command.goto), _update(command))

        for rounds in (None, 1, 2):
            wrong, goto, _ = ask(rounds, [])
            if wrong:
                return r.failed(name, wrong)
            if goto != END:
                return r.failed(name, f"The check found no problem{'' if rounds is None else f' after {rounds} rewrite(s)'}, so the answer can be sent: the run should end.", "END", r.node(goto))
        for rounds in (None, 0, 1):
            wrong, goto, update = ask(rounds, [claim])
            if wrong:
                return r.failed(name, wrong)
            number = (rounds or 0) + 1
            which = "first" if number == 1 else "second"
            if goto != "agent":
                why = ("The draft has a problem and may be rewritten twice. This was only the second check with a problem, so it should go back to agent once more."
                       if number == 2 and goto == "hand_over" else f"The {which} check found a problem. The draft should go back to agent.")
                return r.failed(name, why, "'agent'", r.node(goto))
            before = {r.text(m) for m in history}  # an update may carry the whole conversation: only what is new in it counts
            said = [m for m in r.messages(update) if r.text(m) not in before]
            texts = [r.text(m) for m in said]
            if not any(claim.rstrip(".") in t for t in texts):
                return r.failed(name, "The draft goes back to agent, but the feedback does not. Without it the writer does not know what was wrong. Put feedback into the update, under messages.",
                                "the feedback, in messages", texts or "no message")
            own = " ".join(texts).replace(claim.rstrip("."), "")  # the words around the claim: any will do that say more than "here is a list"
            if len(re.sub(r"\b(problems?|claims?|new_?claims?|lists?|checker|feedback|sentences?|hello|hi|here|found|note|this|these|the|is|are|and|of|in|\w)\b|[\W\d_]", "", own, flags=re.I)) < 3:
                return r.failed(name, "The writer gets the list of claims and no word about what to do with them. Send the text in feedback: it names the claims and asks for a new answer.",
                                "the text in feedback", texts)
            if said[-1].type != "human":
                return r.failed(name, "The feedback should be a human message: those are the ones that the model answers.", "human", said[-1].type)
            if update.get("rounds") != number:
                why = ("The update has to carry rounds, or the loop never ends." if "rounds" not in update
                       else f"This was check number {number}, and rounds already holds that number. Put it into the update as it is.")
                return r.failed(name, f"The draft goes back to agent, but the counter in the state is wrong. {why}", f"rounds: {number}", f"rounds: {update.get('rounds', 'not in the update')}")
        wrong, goto, _ = ask(2, [claim])
        if wrong:
            return r.failed(name, wrong)
        if goto != "hand_over":
            return r.failed(name, "Two rewrites are used up, and the third check still finds a problem. Now a person should take over.", "'hand_over'", r.node(goto))

        # One thread, three questions, in the learner's own graph: every question gets its own rewrites.
        fake.script = lambda b: Reply(claim)
        verdicts = []
        monkeypatch.setattr(reflection, "check", lambda answer, tool_results: verdicts.pop(0) if verdicts else [])
        app, config = reflection.build_graph(), {"configurable": {"thread_id": "one"}, "recursion_limit": 30}

        def chat(*found):
            verdicts[:] = [list(f) for f in found]
            way = []
            for step in app.stream({"messages": [("user", QUESTION)]}, config, stream_mode="updates"):
                way += [n for n in step if n in ("agent", "hand_over")]
            return " > ".join(way)

        try:
            for found, before in [(([claim], [claim], []), "a new chat"), (([claim], [claim], [claim]), "a question that was sent after two rewrites"),
                                  (([claim], []), "a question that was handed over")]:
                want = " > ".join(["agent"] * min(len(found), 3) + (["hand_over"] if found[-1] else []))
                got = chat(*found)
                if got != want:
                    return r.failed(name, f"In one chat, this question came after {before}. It should get its own two rewrites, but the counter still held the old number. When a question is finished, rounds goes back to 0."
                                    if before != "a new chat" else "The graph does not follow the decisions of check_answer.", want, got)
        except GraphRecursionError:
            return r.failed(name, "The run went round and round and never ended. Does every draft that goes back carry the new number in rounds?", "at most three drafts", "no end after 30 steps")

        other = r.with_constant("reflection.py", "MAX_ROUNDS", 1)
        if other:
            other.check = reflection.check  # not the model: one problem for this one question
            verdicts[:] = [[claim]]
            _, goto, _ = ask(1, [], other)
            if goto != "hand_over":
                return r.failed(name, "With MAX_ROUNDS = 1 only one rewrite is allowed, and the second check with a problem should go to hand_over. Compare rounds with MAX_ROUNDS, not with a number of your own.",
                                "'hand_over'", r.node(goto))
        short = sum(c.isalpha() for c in own) < 20
        r.passed(name, "Send it, rewrite it, or hand it to a person: three ways out, and every question starts from zero."
                 + (" Your words for the writer are short, and that is fine. The text that was ready in feedback also asks the writer to keep every fact that the tools gave." if short else ""))
    r.task("revise_or_finish", check)
