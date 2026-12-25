import time

import r
from fake_openai import Reply

FIRST, SECOND = "finding your tickets", "found 2, checking the crew schedule"
REPLY = "T-4471: the East zone crew visits on Wednesday."


def test_progress_events(fake):
    def check():
        from stream import build_graph
        fake.script = lambda b: Reply("ok")
        got, at, began, done = [], [], None, None
        for mode, chunk in build_graph().stream({"phone": "98220"}, stream_mode=["custom", "tasks"]):
            now = time.perf_counter()
            if mode == "custom":
                got.append(chunk)
                at.append(now)
            elif chunk["name"] == "lookup" and "input" in chunk:  # the node starts here, and further down it has finished
                began = now
            elif chunk["name"] == "lookup":
                done = now
        want = [{"progress": FIRST}, {"progress": SECOND}]
        if not got:
            return r.failed("progress_events", "lookup sends nothing to the stream yet. Ask for the stream writer, and give it an event before each wait.", want, "no events")
        if any(not isinstance(c, dict) or "progress" not in c for c in got):
            return r.failed("progress_events", "Every event should be a dictionary with the key progress: the next task reads its text from there.", want, got)
        if got != want:
            return r.failed("progress_events", "The events arrived, but they are not the two texts of the table." if len(got) == 2 else f"lookup sends {len(got)} event(s). It should send two, one before each wait.", want, got)
        one = [c["progress"] for c in build_graph().stream({"phone": "70300"}, stream_mode="custom")]
        if one != [FIRST, SECOND.replace("2", "1")]:
            return r.failed("progress_events", "Phone 70300 has one ticket. The number in the second event should come from the tickets that were found.", SECOND.replace("2", "1"), one[-1])
        began, done = began or at[0], done or now  # without a node of this name, only the distance of the two events counts
        moments = f"{at[0] - began:.1f} s and {at[1] - began:.1f} s after the start of lookup"
        if at[0] - began > 0.3:
            return r.failed("progress_events", "Both texts are right, but they come too late. The first event is sent after the first wait, so the screen stays empty for half a second. Send each event before its wait.",
                            "about 0.0 s and 0.5 s", moments)
        if at[1] - at[0] < 0.3 or done - at[1] < 0.3:
            return r.failed("progress_events", "Both texts are right, but not their moments. The second event belongs between the two waits, half a second after the first.",
                            "about 0.0 s and 0.5 s", moments)
        r.passed("progress_events", "The slow lookup now tells the screen what it is doing.")
    r.task("progress_events", check)


def test_stream_tokens(fake):
    def check():
        import stream
        from langchain.messages import HumanMessage
        from langgraph.config import get_stream_writer
        from langgraph.graph import END, START, StateGraph

        phones = []

        def lookup(state):  # this task does not depend on the learner's own lookup
            phones.append(r.value(state, "phone"))
            get_stream_writer()({"progress": FIRST})
            time.sleep(0.4)
            get_stream_writer()({"progress": SECOND})
            return {"facts": "T-4471: no_water, crew assigned, East zone crew 2, Wednesday 8:00 to 11:00"}

        def classify(state):
            stream.model().invoke([HumanMessage("classify this")])
            return {}

        def graph(*nodes):
            g = StateGraph(stream.Ask)
            names = ["lookup", *nodes, "reply"]
            for name in names:
                g.add_node(name, {"lookup": lookup, "classify": classify, "reply": stream.reply}[name])
            for a, b in zip([START, *names], [*names, END]):
                g.add_edge(a, b)
            return g.compile()

        fake.script = lambda b: Reply("a label nobody should see" if "classify this" in fake.texts(b, "user") else REPLY)
        got, at = [], []
        for pair in stream.events(graph(), "98220"):
            got.append(pair)
            at.append(time.perf_counter())
        asked = list(fake.chat_requests)
        if any(not isinstance(pair, (tuple, list)) or len(pair) != 2 for pair in got):
            return r.failed("stream_tokens", "events should yield pairs: a word for the kind, and the text.", '("token", "T-4471: ")', got[:3])
        kinds = [kind for kind, _ in got]
        if set(kinds) - {"progress", "token"}:
            return r.failed("stream_tokens", "The first part of every pair is either progress or token.", "progress, token", sorted(set(map(str, kinds))))
        tokens, progress = [t for k, t in got if k == "token"], [t for k, t in got if k == "progress"]
        if not all(isinstance(t, str) for t in tokens + progress):
            return r.failed("stream_tokens", "The second part of every pair should be a text, not a whole message or a dictionary.", "texts", [t for t in tokens + progress if not isinstance(t, str)][0])
        empty = tokens.count("")
        if empty:
            return r.failed("stream_tokens", f"{empty} of the pieces are empty. The first and the last pieces of a model carry no text: leave them out.", "no empty piece", f"{empty} empty pieces")
        if tokens == [REPLY]:
            return r.failed("stream_tokens", "The reply still arrives in one piece, after all the waiting. Read the model's pieces from the stream mode messages.", "many small pieces", "1 piece")
        if progress != [FIRST, SECOND]:
            return r.failed("stream_tokens", "The pieces of the reply arrive, but the two progress events are missing or changed. Stream the mode custom too.", [FIRST, SECOND], progress)
        if "".join(tokens) != REPLY or kinds != sorted(kinds):
            return r.failed("stream_tokens", "The progress should come first, and then the pieces of the reply, all of them, in the order of the stream.", REPLY, "".join(tokens))
        if len(asked) > 1:
            return r.failed("stream_tokens", "The pieces are right, but the graph ran more than once: the lookup waited twice, and the reply was paid for twice. One run can carry both modes, as in the example with the pumps.",
                            "one call to the model", f"{len(asked)} calls")
        if asked and not asked[-1].get("stream"):
            return r.failed("stream_tokens", "These pieces were cut out of the finished reply, so the citizen still waits for all of it. The pieces that the model writes come in the stream mode messages.", "pieces from the model", "one finished reply, cut up")
        if at[1] - at[0] < 0.2:
            return r.failed("stream_tokens", "All the pairs arrived together, when the run was over. The screen needs each one at the moment it comes: yield it inside the loop.",
                            "the second event about 0.4 s after the first", f"{at[1] - at[0]:.1f} s after the first")
        mixed = "".join(t for k, t in stream.events(graph("classify"), "70300") if k == "token")
        if phones[-1] != "70300":
            return r.failed("stream_tokens", "events was asked for phone 70300, and the graph got another one. Give the graph the phone that events gets.", "70300", phones[-1])
        if mixed != REPLY:
            return r.failed("stream_tokens", "In a graph with a second model, in a node named classify, its words reached the citizen's screen too. Only the node reply writes to the citizen.", REPLY, mixed)
        r.passed("stream_tokens", "Progress first, then the reply piece by piece: nobody stares at an empty screen."
                 + (" One thing to tidy up: you yield lists of two. That works, and the usual form is a pair, without the square brackets."
                    if any(isinstance(pair, list) for pair in got) else ""))
    r.task("stream_tokens", check)
