import r
from fake_openai import Reply


def _chat(n):
    """n messages, the citizen's and Harsh's in turn: h1 r1 h2 r2 ..."""
    from langchain.messages import AIMessage, HumanMessage
    return [HumanMessage(f"citizen {i // 2 + 1}", id=f"h{i // 2 + 1}") if i % 2 == 0 else AIMessage(f"harsh {i // 2 + 1}", id=f"r{i // 2 + 1}") for i in range(n)]


def test_trim_history(fake):
    def check():
        from chat import KEEP, build_trimmed, recent
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        cases = [(10, ["citizen 4", "harsh 4", "citizen 5", "harsh 5"], "Ten messages should be cut to the last four."),
                 (7, ["citizen 3", "harsh 3", "citizen 4"], "Of seven messages, three should stay: the fourth from the end is a reply whose question was cut off, so it goes too."),
                 (2, ["citizen 1", "harsh 1"], "A short chat stays as it is.")]
        for n, want, message in cases:
            got = recent(_chat(n))
            got = [m.content for m in got] if got is not None else None
            if got != want:
                if got and got[0] == "citizen 1" and n > KEEP and len(got) <= KEEP:
                    message = "The start of the chat was kept, and the newest message was cut off. Keep the end."
                return r.failed("trim_history", message, want, got)
        fake.script = lambda b: Reply("ok")
        app = build_trimmed()
        config = {"configurable": {"thread_id": "t"}}
        for i in range(5):
            app.invoke({"messages": [("user", f"message {i}")]}, config)
        sent = [m for m in fake.chat_requests[-1]["messages"] if m["role"] != "system"]
        if len(sent) > KEEP or sent[-1]["content"] != "message 4":
            return r.failed("trim_history", "respond_trimmed should send only recent(...) to the model.", f"at most {KEEP} messages, the newest last", len(sent))
        r.passed("trim_history", "The state keeps everything; the model sees only the last few messages.")
    r.task("trim_history", check)


def test_summarise_old(fake):
    def check():
        from langgraph.graph.message import add_messages
        from chat import build_summarised, summarise
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        written = "Sunita Pawar, 14 Tilak Nagar lane 3, no water since Monday."
        fake.script = lambda b: Reply(written)
        chat = _chat(8)
        update = summarise({"messages": chat, "summary": "an earlier summary"}) or {}
        if not fake.chat_requests:
            return r.failed("summarise_old", "The model was never asked for a summary.")
        body = fake.chat_requests[-1]
        if "an earlier summary" not in " ".join(fake.texts(body, "system")):
            return r.failed("summarise_old", "The model did not get prompt as its instruction. It also carries the summary so far, so nothing earlier is lost.")
        if "citizen 1" not in " ".join(fake.texts(body, "user")):
            return r.failed("summarise_old", "The model did not get the old messages to read. Send transcript as the human message.")
        if r.text(update.get("summary")) != written or not isinstance(update.get("summary"), str):
            return r.failed("summarise_old", "Return the text the model wrote under the key summary.", written, repr(update.get("summary"))[:160])
        try:  # what the state's own reducer makes of the update
            left = [m.id for m in add_messages(chat, update.get("messages") or [])]
        except ValueError as e:
            return r.failed("summarise_old", f"The reducer could not use the messages in your update: {e}")
        if left != ["h4", "r4"]:
            why = ("No message left the state." if len(left) == 8 else "Every message left the state, also the last two." if not left
                   else "The wrong messages left the state.")
            return r.failed("summarise_old", f"{why} The update should remove the messages in old, and only those.", "the last two messages stay: h4, r4", ", ".join(left) or "none")
        app, config = build_summarised(), {"configurable": {"thread_id": "t"}}
        for i in range(4):
            final = app.invoke({"messages": [("user", f"message {i}")]}, config)
        if len(final["messages"]) != 2 or not final.get("summary"):
            return r.failed("summarise_old", "In the whole graph, a chat of eight messages should end with a summary and two messages.", "2 messages and a summary",
                            f"{len(final['messages'])} messages, summary {final.get('summary')!r}")
        r.passed("summarise_old", "Old messages became a short summary, and left the state.")
    r.task("summarise_old", check)
