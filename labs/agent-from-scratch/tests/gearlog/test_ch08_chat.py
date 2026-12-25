"""Chapter 8, third task: chat.py, a conversation with Gearlog. The program runs as a person runs it, with typed lines, and is judged by what the fake
model received, what stands on the screen and what is in the records. How it is built is the learner's own business."""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import r
from conftest import Reply

FILES = ("agent",)  # the learner's files, loaded before the check begins
TASK = "gearlog_chat"
SECONDS, SCREEN = 45, 300_000  # so long may one conversation take on a busy computer, and so much may it print
NOTE = "ROPE-07 hangs wet in the drying room."


def talk(*lines):
    """chat.py with these typed lines, and then the end of the input, as Ctrl+D makes it: (the screen, the errors, how it ended: "", "never" or why)."""
    with tempfile.TemporaryFile() as typed, tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        typed.write("".join(f"{line}\n" for line in lines).encode())
        typed.seek(0)
        p, began, ended = subprocess.Popen([sys.executable, "-u", "chat.py"], stdin=typed, stdout=out, stderr=err), time.time(), ""
        while p.poll() is None:
            if time.time() - began > SECONDS or os.fstat(out.fileno()).st_size + os.fstat(err.fileno()).st_size > SCREEN:
                p.kill()
                p.wait()
                ended = "never"
                break
            time.sleep(0.03)
        out.seek(0)
        err.seek(0)
        screen, errors = (f.read(SCREEN).decode("utf-8", "replace") for f in (out, err))
    if not ended and p.returncode:
        at = re.findall(rf'File "{re.escape(os.getcwd())}/(\w+\.py)", line (\d+)', errors)
        last = next((x for x in reversed(errors.strip().splitlines()) if x.strip()), f"exit code {p.returncode}")
        ended = f"{last.strip()[:220]}" + (f" ({at[-1][0]}, line {at[-1][1]})" if at else "")
    return screen, errors, ended


TYPED: list[str] = []  # the questions of the conversation that runs just now


def newest(body):
    """The newest thing that the person said, in a request to the model. It is the last user message, or stands at the end of it: somebody may pack
    the whole conversation into one message."""
    said = [str(m.get("content")) for m in body.get("messages", []) if m.get("role") == "user"]
    if not said:
        return ""
    known = [q for q in TYPED if q in said[-1]]
    return max(known, key=said[-1].rfind) if known else (said[-1].strip().splitlines() or [""])[-1].strip()


def model(plan):
    """A model that answers by the newest question: {question: its replies, one after the other}."""
    left = {q: list(replies) for q, replies in plan.items()}
    TYPED[:] = list(plan)
    return lambda body: left[newest(body)].pop(0) if left.get(newest(body)) else Reply("(nothing to add)")


def texts(body, role):
    return [str(m.get("content")) for m in body["messages"] if m.get("role") == role and m.get("content")]


def words(text):
    return set(re.findall(r"\w+", text.lower()))


def stopped(ended, errors, when):
    """What to say when a conversation did not end by itself, or None."""
    if r.FAKE.refused:
        return f"{when}, the model's server refused a request: " + r.sentence(r.FAKE.refused[-1])
    if ended == "never":
        return (f"{when}, chat.py never came to an end. The typed lines are over then, as with Ctrl+D, and input() raises EOFError: end the conversation "
                "there. Going on would ask an empty chair for ever.")
    if "EOFError" in ended:
        return (f"{when}, the person pressed Ctrl+D, and chat.py stopped with {ended}. input() raises EOFError when nobody will type any more. Catch it, say "
                "goodbye, and end.")
    if ended.startswith("KeyError: 'tool_calls'"):
        return f"{when}, chat.py stopped with {ended}. A reply in plain words has no \"tool_calls\" key at all: reply.get(\"tool_calls\") gives None there."
    return f"{when}, chat.py stopped with {ended}." if ended else None


def test_gearlog_chat(fake):
    def check():
        no = lambda message, *boxes: r.failed(TASK, message, *boxes)
        if not os.path.exists("chat.py"):
            return no("the file 08-gearlog/chat.py is missing. Make it anew, or bring it back with Reset lab.")
        try:
            tree = ast.parse(open("chat.py", encoding="utf-8").read())
        except SyntaxError as e:
            return no(f"Python cannot read chat.py, line {e.lineno}: {e.msg}.")
        if not [x for x in tree.body if not isinstance(x, ast.Expr)]:
            return no("chat.py is still empty. It holds a comment, and no conversation yet.")
        import agent
        import context
        import store

        # 1. The conversation: two questions, the second one means nothing without the first. Between them, two empty lines.
        first, second = "How many ropes are free on 2026-12-06?", "And on the day after?"
        one, two = "Eight ropes are free that Sunday.", "Ten of them on Monday."
        os.makedirs("memory", exist_ok=True)
        json.dump([NOTE], open(os.path.join("memory", "notes.json"), "w"))
        fake.script = model({first: [Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-06"}), Reply(one)],
                             second: [Reply.tool("check_stock", {"kind": "rope", "date": "2026-12-07"}), Reply(two)]})
        screen, errors, ended = talk(first, "", "   ", second, "bye")
        got, asked = list(fake.chat_requests), [newest(b) for b in fake.chat_requests]
        if not got:
            return no(stopped(ended, errors, "Before the first question reached the model") or "Two questions were typed, and none of them reached the model.",
                      "at least two calls to the model", "none")
        if any(x.lower() in ("bye", "bye.") for x in asked):
            return no("The person typed bye, and that went to the model as a question. A line that says only bye ends the conversation.", "no call for bye", "bye")
        if any(m.get("role") == "user" and not str(m.get("content") or "").strip() for b in got for m in b["messages"]):
            return no("The person pressed Enter on an empty line, and that went to the model as a question. It costs money, and the model answers something "
                      "that nobody asked. An empty line sends nothing.", "2 questions", "an empty one, too")
        why = stopped(ended, errors, "In a conversation of two questions, with bye at the end")
        if why:
            return no(why)
        if first not in asked:
            return no("The first question did not reach the model as it was typed.", first, asked[0])
        if one not in screen:
            return no("The model answered the first question, and the answer does not stand on the screen.", one, screen.strip()[-200:] or "nothing")
        if second not in asked:
            return no("After the first answer, the person typed a second question, and it never reached the model. A conversation goes on until somebody says "
                      "bye.", f"{first} / {second}", " / ".join(dict.fromkeys(asked)))
        call = got[asked.index(second)]
        everything = "\n".join(str(m.get("content")) for m in call["messages"])
        if first not in everything:
            return no(f"The person asked \"{first}\", then \"{second}\". The second call carried nothing of what was said before, so the model cannot know what "
                      "\"the day after\" means. It remembers nothing by itself (chapter 1): every call has to bring the conversation so far.",
                      "both questions, and the answer between them", " / ".join(texts(call, "user")))
        if one not in everything:
            return no("The second call carries the first question, but not what Gearlog answered to it. Its own words belong to the conversation, too: without "
                      "them, Gearlog does not know what it has told you.", one, " / ".join(texts(call, "assistant")) or "no answer of Gearlog")
        system = " ".join(texts(call, "system") + texts(call, "developer"))
        if agent.SYSTEM not in system:
            return no("A call went out without Gearlog's instructions (SYSTEM). Then it does not know which day it is, and that it must look things up.",
                      agent.SYSTEM[:60] + "...", system[:80] or "no system message")
        if NOTE not in everything:
            return no("There is a note from an earlier session in memory/notes.json, and Gearlog did not get it in this conversation. The command gets its notes "
                      "from notes.system_prompt(...).", NOTE, system[-120:])
        if not all(b.get("tools") for b in got):
            return no("A call went out without the tools. Then Gearlog cannot look anything up, and it guesses.", "tools in every call", "no tools")
        if two not in screen:
            return no("The answer to the second question does not stand on the screen.", two, screen.strip()[-200:])
        little = []
        between, end = screen.split(one, 1)[1].split(two, 1)[0], screen.split(two, 1)[1]
        if not words(end) - words(between):
            little.append("at the end, nothing is said. A short goodbye tells the person that the program has ended, and has not died.")
        trace = os.environ["GEARLOG_TRACE"]
        if not os.path.exists(trace) or first not in open(trace, encoding="utf-8").read():
            little.append("trace.jsonl knows nothing of this conversation. agent.run writes it by itself; a loop of your own can do it, too (tracelog.start and "
                          "tracelog.record, chapter 7).")

        # 2. Nobody says bye: the input simply ends, as with Ctrl+D.
        fake.reset()
        fake.script = model({first: [Reply(one)]})
        screen, errors, ended = talk(first)
        why = stopped(ended, errors, "After the first answer")
        if why:
            return no(why)

        # 3. Before it writes, Gearlog asks.
        fake.reset()
        shutil.rmtree("state", ignore_errors=True)
        ropes, litter, what = "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06.", "And one stretcher for the same sweep.", "What have you booked for us?"
        fake.script = model({
            ropes: [Reply.tool("reserve_gear", {"kind": "rope", "count": 3, "date": "2026-12-06", "mission": "Hampta Pass sweep"}), Reply("The ropes are yours.")],
            litter: [Reply.tool("reserve_gear", {"kind": "stretcher", "count": 1, "date": "2026-12-06", "mission": "Hampta Pass sweep"}), Reply("No stretcher, then.")],
            what: [Reply("Three ropes.")]})
        before = len(store.reservations())
        screen, errors, ended = talk(ropes, "y", litter, "n", what, "bye")
        asked = [newest(b) for b in fake.chat_requests]
        new = [x["gear_id"] for x in store.reservations()[before:]]
        said = [x for x in ("y", "n") if x in asked]
        if said:
            return no(f"Gearlog wanted to book gear, and nobody was asked: the {said[0]} that the person typed went to the model as a new question. Before anything is "
                      "written, a person says yes or no (chapter 6). The command does it with agent.ask.", "a question before each booking", f"{len(new)} pieces booked")
        why = stopped(ended, errors, "In a conversation with two bookings, one allowed and one not")
        if why:
            return no(why)
        booked = {k: sum(g.startswith(k) for g in new) for k in ("ROPE", "STR")}
        if booked["STR"]:
            return no("The person answered n, and the stretcher is booked all the same.", "3 ropes", ", ".join(new))
        if booked["ROPE"] != 3:
            return no("The person answered y, and " + ("nothing is booked." if not booked["ROPE"] else f"{booked['ROPE']} ropes are booked, not 3: one yes is one booking."),
                      "3 ropes", ", ".join(new) or "nothing")
        if what not in asked:
            return no("After the n, the conversation did not go on: the next question never reached the model. A no ends one booking, and not the talk.", what,
                      " / ".join(dict.fromkeys(asked)))

        # 4. A question that would never end, and then an ordinary one that needs a few steps.
        fake.reset()
        shutil.rmtree("state", ignore_errors=True)
        endless, normal, done = "Look for a day with twenty free ropes.", "Then how many stretchers are free on 2026-12-05?", "Two stretchers."
        days = iter(range(1, 200))
        rest = model({normal: [Reply.tool("check_stock", {"kind": k, "date": "2026-12-05"}) for k in ("stretcher", "rope", "stretcher")] + [Reply(done)]})
        fake.script = lambda body: (Reply.tool("check_stock", {"kind": "rope", "date": f"2027-{next(days) % 12 + 1:02d}-10"})
                                    if newest(body) == endless and sum(newest(b) == endless for b in fake.chat_requests) < 40 else rest(body))
        screen4, errors, ended = talk(endless, normal, "bye")
        asked = [newest(b) for b in fake.chat_requests]
        steps = asked.count(endless)
        if steps > agent.MAX_STEPS:
            return no(f"One question made {'40 calls and more' if steps >= 40 else f'{steps} calls'} to the model, because the model asked for one tool after the other. "
                      f"agent.MAX_STEPS says {agent.MAX_STEPS} at most: a question that never ends costs money as long as nobody stops it (chapter 3).",
                      f"{agent.MAX_STEPS} calls at most", f"{steps} calls")
        why = stopped(ended, errors, f"After a question that used up its {agent.MAX_STEPS} steps")
        if why:
            return no(why)
        if normal not in asked:
            return no("Gearlog stopped a question that took too many steps, and with it the whole conversation. The next question never reached the model.", normal,
                      " / ".join(dict.fromkeys(asked)))
        if done not in screen4:
            return no(f"After a question that used up all its steps, the next one needs four calls, and Gearlog gave up on it after {asked.count(normal)}. Each question "
                      f"has {agent.MAX_STEPS} steps of its own.", done, screen4.strip()[-160:])
        told = screen4.split(done, 1)[0]
        if not words(told) - words(screen) - words(between) - {"none"}:
            return no(f"When its {agent.MAX_STEPS} steps are used up, Gearlog must say so. " + ("On the screen stands None: the function came to its end without a "
                      "return." if "None" in told else "The person sees nothing at all, and does not know whether to wait."), "a word for the person", told.strip()[-120:] or "nothing")

        # 5. A long talk: it no longer fits into the budget.
        fake.reset()
        many = [f"Question {n}: what must the team in area {n} know about its gear before it leaves the store room?" for n in range(1, 13)]
        long = {q: f"Answer {n}. " + " ".join(f"Point {n}.{k}: check the piece, write its number down, and hang it back dry." for k in range(1, 22)) for n, q in enumerate(many, 1)}
        fake.script = model({q: [Reply(a)] for q, a in long.items()})
        _, errors, ended = talk(*many, "bye")
        why = stopped(ended, errors, "In a long conversation")
        if why:
            return no(why)
        for n, q in enumerate(many, 1):
            body = next((b for b in fake.chat_requests if newest(b) == q), None)
            if body is None:
                return no(f"A long conversation broke off: question {n} of {len(many)} never reached the model.")
            size, sent = sum(context.tokens(m) for m in body["messages"]), " ".join(str(m.get("content")) for m in body["messages"])
            if size > agent.BUDGET:
                return no(f"In a long conversation, the call for question {n} carries {size:,} tokens, as context.tokens counts, and agent.BUDGET allows {agent.BUDGET:,}. "
                          "Everything that was ever said goes along. Send only what fits (chapter 5).", f"{agent.BUDGET:,} tokens at most", f"{size:,} tokens")
            if agent.SYSTEM not in sent:
                return no(f"In a long conversation, the call for question {n} went out without Gearlog's instructions. They stay, whatever else is left out.",
                          "the instructions and the newest question", "no instructions")
            past = [m for k in range(1, n) for m in ({"content": many[k - 1]}, {"content": long[many[k - 1]]})]  # the oldest first
            there = [m["content"] in sent for m in past]
            if all(there):
                continue
            gap = max(k for k, x in enumerate(there) if not x)  # the newest thing that was left out
            if any(there[:gap]):
                return no(f"In a long conversation, the call for question {n} left out something newer, and kept something older. The oldest part goes first, because "
                          "people speak of what was said last.", "the newest part of the conversation", "a gap in it")
            partner = gap - 1 if gap % 2 else gap + 1  # a question and its answer stand side by side
            need = context.tokens(past[gap]) + (0 if there[partner] else context.tokens(past[partner]))
            if agent.BUDGET - size >= need and size < 0.6 * agent.BUDGET:  # some room to spare, for the results of tools, is wise
                return no(f"In a long conversation, the call for question {n} carries only {size:,} tokens, although {agent.BUDGET:,} are allowed. More of what was said "
                          "would have fitted, and Gearlog has forgotten it for nothing. Leave out only what does not fit.", f"up to {agent.BUDGET:,} tokens", f"{size:,} tokens")

        # 6. The commands of before begin every question with an empty memory, also when agent.py has changed.
        fake.reset()
        shutil.rmtree("state", ignore_errors=True)
        for q in (first, second):
            _, trouble = r.attempt(agent.run, q)
            if trouble:
                return no(f"chat.py works, but agent.run(\"{q}\"), as python evaluate.py calls it, does not any more: {trouble}")
        if first in "\n".join(texts(fake.chat_requests[-1], "user")):
            return no("chat.py works. But python evaluate.py asks several questions in one program, and now each of them carries the ones before it: agent.run remembers, "
                      "although nobody handed it a conversation. (A default value like messages=[] is made only once, and every call gets the same list. Take None "
                      "there, and make a new list inside.)", "one question", " / ".join(texts(fake.chat_requests[-1], "user")))
        r.passed(TASK, "You can talk with Gearlog now. It knows what was said, asks before it writes, stays inside its budget and its steps, and says goodbye. Nobody "
                 "showed you the way: you found it." + ("" if not little else " One small thing: " + " And ".join(little)))
    r.task(TASK, check)
