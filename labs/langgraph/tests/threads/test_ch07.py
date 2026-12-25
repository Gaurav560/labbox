import os
import sqlite3
import tempfile

import r
from fake_openai import Reply


def _said(fake, n=-1):
    """The citizen's messages that reached the model in one request."""
    return fake.texts(fake.chat_requests[n], "user")


def test_thread_memory(fake):
    def check():
        from langgraph.checkpoint.memory import InMemorySaver
        from chat import ask, build_graph
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        fake.script = lambda b: Reply(f"answer {len(fake.chat_requests)}")
        given = InMemorySaver()
        app = build_graph(given)
        ask(app, "98220", "No water in Tilak Nagar")
        second = ask(app, "98220", "Any update?")
        want = ["No water in Tilak Nagar", "Any update?"]
        if _said(fake) != want:
            why = "Is the graph compiled with the checkpointer it was given?" if not app.checkpointer else "Does ask name the same thread for the same phone?"
            return r.failed("thread_memory", f"The second message from phone 98220 reached the model without the first one. {why}", want, _said(fake))
        if not app.checkpointer:
            return r.failed("thread_memory", "The model got both messages, but your own code keeps them in a variable. Every run of main.py is a new program, and there the variable is empty. Compile the graph with the checkpointer that build_graph is given.",
                            "a graph with the given checkpointer", "a graph without one")
        if second != "answer 2":
            return r.failed("thread_memory", "The chat is remembered, but ask did not return Harsh's newest answer: it is the text of the last message.", "answer 2", second)
        ask(app, "70300", "Any update?")
        if _said(fake) != ["Any update?"]:
            return r.failed("thread_memory", "Phone 70300 got the messages of phone 98220. Each phone number needs a thread of its own.", ["Any update?"], _said(fake))
        saved = app.get_state({"configurable": {"thread_id": "98220"}}).values.get("messages", [])
        if len(saved) != 4:
            return r.failed("thread_memory", "The chats are separate, but no thread is called 98220. Use the phone number itself as the id: main.py looks the chat up under it.",
                            "4 messages in thread 98220", f"{len(saved)} messages")
        if given.get_tuple({"configurable": {"thread_id": "98220"}}) is None:
            return r.failed("thread_memory", "The chats are right, but nothing was saved in the checkpointer that build_graph was given: the graph uses another one. "
                            "main.py hands build_graph a saver that writes to a file, and that file would never hold a chat. Compile the graph with the checkpointer that comes in as the parameter.",
                            "thread 98220 in the checkpointer that was given", f"nothing there; the graph uses its own {type(app.checkpointer).__name__}")
        r.passed("thread_memory", "One thread per phone: the checkpointer saved each conversation, and only its own.")
    r.task("thread_memory", check)


def _visits(saver):
    """A small graph of our own on the learner's saver, so this task does not depend on the other one."""
    from langgraph.graph import END, START, MessagesState, StateGraph
    g = StateGraph(MessagesState)
    g.add_node("note", lambda state: {})
    g.add_edge(START, "note")
    g.add_edge("note", END)
    return lambda text: len(g.compile(checkpointer=saver).invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": "98220"}})["messages"])


def test_sqlite_saver():
    def check():
        from langgraph.checkpoint.sqlite import SqliteSaver
        from chat import open_saver
        path = os.path.join(tempfile.mkdtemp(), "harsh.db")
        saver = open_saver(path)
        if saver is None:
            return r.failed("sqlite_saver", "open_saver returned nothing, so the graph would have no memory. Return a SqliteSaver.", "a SqliteSaver", "None")
        if not isinstance(saver, SqliteSaver):
            why = ("from_conn_string gives an object for a with block, not a saver. Build the saver from an open connection instead."
                   if hasattr(saver, "__enter__") and not isinstance(saver, sqlite3.Connection) else "Wrap the open connection in a SqliteSaver.")
            return r.failed("sqlite_saver", f"open_saver should return a SqliteSaver. {why}", "a SqliteSaver", type(saver).__name__)
        if not isinstance(saver.conn, sqlite3.Connection):
            return r.failed("sqlite_saver", "SqliteSaver needs an open connection, and it got something else. sqlite3.connect opens the file and gives you the connection.", "a sqlite3 connection", repr(saver.conn))
        try:
            _visits(saver)("No water in Tilak Nagar")
        except sqlite3.ProgrammingError as e:
            what = f"ProgrammingError: {str(e).split('.')[0]}"
            if "closed" in str(e):
                return r.failed("sqlite_saver", f"The file is closed again before the graph can use it: {what}. A with block closes it as soon as open_saver returns. Open the connection without with, then it stays open.",
                                "an open connection", "a closed one")
            return r.failed("sqlite_saver", f"LangGraph uses the connection from a worker thread, and sqlite3 refused: {what}. One setting of sqlite3.connect allows it.")
        if not os.path.exists(path):
            return r.failed("sqlite_saver", "The saver works, but not on the file it was asked for. Open the path that open_saver is given.", path, "no such file")
        found = _visits(open_saver(path))("Any update?")
        if found != 2:
            return r.failed("sqlite_saver", "A new saver on the same file should find the message that was saved before.", "2 messages", f"{found} message(s)")
        r.passed("sqlite_saver", "The file survives a restart: a new saver on the same file finds the thread.")
    r.task("sqlite_saver", check)
