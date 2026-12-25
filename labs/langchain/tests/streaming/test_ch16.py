import threading

import r
from fake_openai import Reply
from langchain.agents import create_agent

ANSWER = "Storing 30 crates for 6 days costs Rs 360"  # its last piece is a bare number, like the tool's result
TWICE = "the agent ran twice for one question, and the co-op pays for both runs. Everything you need comes from one stream."


def agent_for(fake, *first, words=None):
    """An agent of our own, with the co-op's tools. The model first asks for the tools in first (with a few words, if there are any), then answers."""
    from coop_tools import mandi_price, storage_cost
    fake.script = lambda body: Reply(words, tools=list(first)) if first and len(fake.chat_requests) == 1 else Reply(ANSWER)
    return create_agent("openai:ai-chat", tools=[mandi_price, storage_cost], system_prompt="The agent of this check.")


def called(task, function, *args):
    """Calls the learner's function. An error about the shape of a part gets a sentence more."""
    try:
        return True, function(*args)
    except (KeyError, TypeError, ValueError) as e:
        more = ""
        if isinstance(e, KeyError) and str(e) in ("'messages'", "'model'", "'tools'"):
            more = " In the mode updates, data holds the name of the step that has just finished, and under this name its new messages. Go through data with items(), as bus_stream.py does."
        elif "'data'" in str(e) or "values to unpack" in str(e) or "indices must be" in str(e):
            more = " With version=\"v2\" every part of the stream is a dictionary, and what you want is under its name data."
        r.failed(task, r.explain(e) + more)
        return False, None


def other_agent(task, fake) -> bool:
    if "The agent of this check." in " ".join(fake.texts(fake.chat_requests[0], "system")):
        return False
    r.failed(task, "your function asked another model or another agent. Use the one that it is given, its argument agent.")
    return True


def test_stream_steps(fake):
    def check():
        from streaming import steps
        seen = []

        def on_line(line):
            seen.append((line, len(fake.chat_requests)))

        agent = agent_for(fake, ("storage_cost", {"crates": 30, "days": 6}), ("mandi_price", {"crop": "tomato"}), words="I will look it up.")
        fine, got = called("stream_steps", steps, agent, "30 crates, 6 days?", on_line)
        if not fine:
            return
        if not fake.chat_requests:
            return r.failed("stream_steps", f"steps gives back {got!r} and never asks the agent. Loop over the agent's stream method.")
        if other_agent("stream_steps", fake):
            return
        if fake.texts(fake.chat_requests[0], "user") != ["30 crates, 6 days?"]:
            return r.failed("stream_steps", "the agent should get the question as the user's message.", ["30 crates, 6 days?"], fake.texts(fake.chat_requests[0], "user"))
        if got is None:
            return r.failed("stream_steps", "steps gives back None: the return is missing.")
        want = ["model: asks for storage_cost", "model: asks for mandi_price", "tools: ToolMessage", "tools: ToolMessage", "model: AIMessage"]
        if not isinstance(got, list) or [str(line) for line in got] != want:
            why = "steps should give back one line for every tool call and for every other message, in the order of the run."
            if got and isinstance(got, list) and got == want[:len(got)]:
                why = "the list ends too early. A return belongs behind the loops, not inside one of them."
            elif got and isinstance(got, list) and len(got) < len(want):
                why += " In this run the model asks for two tools in one message, so there are five lines."
            if got == [] and seen:
                why = "on_line got the lines, but the list is empty. Every line goes into the list too."
            elif isinstance(got, list) and len(got) == len(want) + 1:
                why += " A message with tool calls gets the lines of its calls, and no line with AIMessage beside them."
            elif isinstance(got, list) and any(str(line).endswith((": tool", ": ai")) for line in got):
                why += " The kind of a message is the name of its class, type(message).__name__."
            elif isinstance(got, list) and any("AIMessage" in str(line) and "model" in str(line) for line in got[:1]):
                why = "the first message of the model holds tool calls, and a few words too. The tool calls decide: its lines say what it asks for, not AIMessage."
            return r.failed("stream_steps", why, want, got)
        lines = [line for line, _ in seen]
        if not lines:
            return r.failed("stream_steps", "the lines are right, but on_line was never called. Give it every line, so that a screen can show it.")
        if lines != want:
            return r.failed("stream_steps", "on_line should get the same lines as the list, each of them once.", want, lines)
        if seen[0][1] > 1:
            return r.failed("stream_steps", "the lines are right, but on_line got them only after the whole run had ended. Call it inside the loop, as soon as a line exists.",
                            "the first line after 1 model call", f"the first line after {seen[0][1]} model calls")
        if len(fake.chat_requests) > 2:
            return r.failed("stream_steps", TWICE)
        seen.clear()
        got = steps(agent_for(fake), "Hello!", on_line)
        if got != ["model: AIMessage"]:
            return r.failed("stream_steps", "a run without tools has one message, the answer.", ["model: AIMessage"], got)
        r.passed("stream_steps", "Every step is reported the moment it has finished: the model asked, the tools ran, the model answered.")
    r.task("stream_steps", check)


def test_stream_answer_text(fake):
    def check():
        from streaming import answer_text
        agent = agent_for(fake, ("storage_cost", {"crates": 30, "days": 6}))
        fake.hold = threading.Event()
        pieces = []

        def on_piece(piece):
            pieces.append(piece)
            if piece:
                fake.hold.set()

        fine, got = called("stream_answer_text", answer_text, agent, "30 crates, 6 days?", on_piece)
        if not fine:
            return
        if not fake.chat_requests:
            return r.failed("stream_answer_text", f"answer_text gives back {got!r} and never asks the agent. Loop over the agent's stream method.")
        if other_agent("stream_answer_text", fake):
            return
        if fake.texts(fake.chat_requests[0], "user") != ["30 crates, 6 days?"]:
            return r.failed("stream_answer_text", "the agent should get the question as the user's message.", ["30 crates, 6 days?"], fake.texts(fake.chat_requests[0], "user"))
        if not pieces:
            return r.failed("stream_answer_text", "on_piece was never called. Give it the text of every piece of the answer, inside the loop.")
        if not all(isinstance(p, str) for p in pieces):
            wrong = next(p for p in pieces if not isinstance(p, str))
            return r.failed("stream_answer_text", "on_piece must get text. Give it the content of the piece, not the piece itself.", "a str", type(wrong).__name__)
        shown = "".join(pieces)
        if shown.startswith("360"):
            return r.failed("stream_answer_text", "the member sees the raw result of the tool, 360, in front of the answer. Keep only the pieces that come from the step model.", ANSWER, shown)
        if "" in pieces:
            return r.failed("stream_answer_text", "on_piece also got pieces without any text. They belong to the model's tool calls and to the ends of the stream. Leave them out.", "only pieces with text", pieces[:6])
        if shown != ANSWER:
            why = " Only the beginning came. A return belongs behind the loop, not inside it." if shown and ANSWER.startswith(shown) and got is not None and len(shown) < 12 else ""
            if shown == ANSWER.removesuffix("360"):
                why = " The number at the end is missing, though it belongs to the answer. Look at the step that a piece comes from, not at its text."
            return r.failed("stream_answer_text", "the pieces that on_piece got do not make up the answer." + why, ANSWER, shown)
        if len(pieces) < 4:
            return r.failed("stream_answer_text", "on_piece got the answer in one go. Call it for every piece, inside the loop.", "several pieces", pieces)
        if got != ANSWER:
            why = " None means that the return is missing." if got is None else " It is empty: every piece that on_piece gets goes into the list pieces too." if got == "" else ""
            return r.failed("stream_answer_text", "answer_text should give back the whole answer as one text, all pieces joined." + why, ANSWER, got)
        if len(fake.chat_requests) > 2:
            return r.failed("stream_answer_text", TWICE)
        if fake.late:
            return r.failed("stream_answer_text", "the pieces are right, but on_piece got them only when the whole answer was there. Call it inside the loop, as soon as a piece arrives.")
        r.passed("stream_answer_text", "The member reads the answer while it is written, and the tool's result stays out of the text.")
    r.task("stream_answer_text", check)
