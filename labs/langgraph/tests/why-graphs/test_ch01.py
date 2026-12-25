import re
from typing import TypedDict

import r

NODES = ["classify", "write_reply"]


def _not_a_graph(g) -> str:
    """Why this value of build_graph() cannot run, or "" when it can."""
    from langgraph.graph import StateGraph
    if g is None:
        return "build_graph() returned nothing. End it with a return of the compiled graph."
    if isinstance(g, StateGraph):
        return "build_graph() returned the builder, which cannot run. Compile it, and return what compile() gives you."
    if getattr(g, "__name__", "") == "compile":
        return "build_graph() returned the method compile itself. Without brackets behind its name it is never called. Call it, and return what it gives you."
    if isinstance(g, dict):
        return "build_graph() returned the state that a run left behind. Return the compiled graph instead: main.py calls invoke on it."
    if not hasattr(g, "invoke"):
        return f"build_graph() should return the compiled graph. It returned a value of the type {type(g).__name__}."
    return ""


def _why_no_reply(g) -> str:
    """The run ended before write_reply: is the edge missing, or did it come too late?"""
    if ("classify", "write_reply") in getattr(getattr(g, "builder", None), "edges", ()):
        return ("The run stopped after classify: the state has a kind but no reply. Your edge to write_reply was added after compile(), "
                "and a compiled graph does not see it. Add every edge first, then compile.")
    return "The run stopped after classify: the state has a kind but no reply. Which edge leads from classify to write_reply?"


def test_first_graph():
    def check():
        from langgraph.errors import GraphRecursionError
        from graph import build_graph
        try:
            g = build_graph()
        except ValueError as e:
            if re.search(r"unknown node ['`](START|END)['`]", str(e)):
                return r.failed("first_graph", f"compile() stopped: {str(e).splitlines()[0]}. Write START and END without quotes. They are names that this file imports from langgraph.graph, not texts.")
            raise
        if problem := _not_a_graph(g):
            return r.failed("first_graph", problem)
        names = [n for n in getattr(g, "nodes", NODES) if n != "__start__"]
        if sorted(names) != sorted(NODES):
            return r.failed("first_graph", "The graph needs two nodes, and their names are classify and write_reply.", NODES, names)
        for text, kind, hours in [("Brown water from the tap", "dirty_water", 4), ("My bill shows 900 litres a day", "billing", 72)]:
            want = f"kind {kind} and a reply promising {hours} hours"
            try:
                final = g.invoke({"text": text}, {"recursion_limit": 20})
            except GraphRecursionError:
                return r.failed("first_graph", "The run goes round and round and never ends. After write_reply it should stop: does an edge lead back to classify, or to write_reply itself?", want, "no end after 20 steps")
            except KeyError as e:
                if e.args and e.args[0] in ("kind", "", None):
                    return r.failed("first_graph", "The function write_reply ran before the state had a kind. Does the run begin at classify, and only then go on to write_reply? And does each node run the function of its own name?")
                raise
            if "kind" not in final and "reply" not in final:
                return r.failed("first_graph", "The run ended without a kind and without a reply. Does a path lead from START through both nodes?", want, final)
            if not final.get("reply"):
                return r.failed("first_graph", _why_no_reply(g), want, final)
            if final.get("kind") != kind or not re.search(rf"\b{hours} hours", final["reply"]):
                return r.failed("first_graph", f'For "{text}" the kind or the hours are not right. The node classify runs the function classify of this file, and write_reply runs write_reply.', want, final)
        r.passed("first_graph", "Two nodes, three edges, one state: a complaint went in and came out classified with a reply.")
    r.task("first_graph", check)


class _Other(TypedDict, total=False):
    text: str


def _other_graph():
    """A graph with other names, added in another order than they run, and with two nodes of which every complaint meets
    only one. A list that is written by hand, sorted, or read from the graph's nodes cannot be right for it."""
    from langgraph.graph import END, START, StateGraph
    g = StateGraph(_Other)
    for n in ["repair", "answer", "listen", "call_doctor"]:
        g.add_node(n, lambda state: {"text": state["text"]})
    g.add_edge(START, "listen")
    g.add_conditional_edges("listen", lambda state: "repair" if "burst" in state["text"] else "call_doctor", ["repair", "call_doctor"])
    g.add_edge("repair", "answer")
    g.add_edge("call_doctor", "answer")
    g.add_edge("answer", END)
    return g.compile()


def _steps_on(other, text: str):
    """The learner's steps(text), while every run is a run of the other graph. So it does not matter where the learner's
    graph is built (in steps(), in a helper, once for the whole file), nor how it is run: stream, astream or invoke, which
    hands over the output_keys of the learner's own graph."""
    import graph
    from langgraph.pregel import Pregel
    stream, astream = Pregel.stream, Pregel.astream
    Pregel.stream = lambda self, *args, output_keys=None, **kwargs: stream(other, *args, **kwargs)
    Pregel.astream = lambda self, *args, output_keys=None, **kwargs: astream(other, *args, **kwargs)
    try:
        return graph.steps(text)
    finally:
        Pregel.stream, Pregel.astream = stream, astream


def _goes_through_both(g) -> bool:
    if _not_a_graph(g):
        return False
    try:
        return [n for update in g.stream({"text": "Pipe burst near the school"}, stream_mode="updates") for n in update] == NODES
    except Exception:  # noqa: BLE001  the first task says what is wrong with the graph
        return False


def _what_is_wrong(got) -> str:
    """For the learner's own graph, in which classify and then write_reply ran."""
    if got is None:
        return "steps() returned nothing. print only shows the names, and the caller still gets None. Collect them in a list, and return it."
    if not isinstance(got, list):
        kind = {"str": "one text", "dict": "a dictionary", "set": "a set, which keeps no order"}.get(type(got).__name__, f"a {type(got).__name__}")
        return f"steps() returned {kind}. The caller needs a list, with one name for each node that ran."
    if not got:
        return "steps() returned an empty list. Stream the graph and collect the name of every node that ran."
    if any(isinstance(item, dict) for item in got):
        return "The list holds the whole updates. Keep only the key of each one: it is the name of the node."
    if any(not isinstance(item, str) for item in got):
        return f"Every item of the list should be a name, a text like 'classify'. Yours has items of the type {type(got[0]).__name__}."
    if "text" in got or "kind" in got:
        return "These are the keys of the state, not the names of nodes. In the values mode each item is the whole state. In the updates mode the key of each item is the name of a node."
    if got == NODES[:1]:
        return "Only the first name came back. Is the return inside the loop? It belongs after the loop, when every name is collected."
    if got == NODES[1:]:
        return "Only the last name came back. Every update brings a name: add each one to the list."
    return "steps() should return a list with one name for each node that ran, in order. In the updates mode, the name is the key of each item."


def test_trace_steps():
    def check():
        import graph
        if not _goes_through_both(graph.build_graph()):
            return r.failed("trace_steps", "First finish build_graph(), the task above. Its run does not go through classify and then write_reply yet.")
        got = graph.steps("Pipe burst near the school")
        if got != NODES:
            return r.failed("trace_steps", _what_is_wrong(got), NODES, got)
        other = _other_graph()
        for text, want in [("Pipe burst near the school", ["listen", "repair", "answer"]), ("The water makes us ill", ["listen", "call_doctor", "answer"])]:
            got = _steps_on(other, text)
            if got == want:
                continue
            why = "The names should come from the updates of that run, one for each node that ran."
            if isinstance(got, list) and all(isinstance(name, str) for name in got):
                if set(got) & set(NODES):
                    why = "It still returned names of your own graph. Read them from the updates of that run. A name that you write into the function, or take from the graph's list of nodes, does not say what ran."
                elif sorted(got) == sorted(want):
                    why = "The names are right, but not in the order the nodes ran. Keep them in the order in which the updates arrive."
                elif got == ["listen", "repair", "answer"]:
                    why = "Those are the steps of another complaint. Give the graph the text that steps() gets."
                elif set(got) > set(want):
                    why = "One of them did not run for this complaint. Read the names from the updates of the run, not from the graph's list of nodes."
            return r.failed("trace_steps", f'Check ran steps("{text}") on a graph with other nodes. {why}', want, got)
        r.passed("trace_steps", "A graph is observable: every node reports when it has run, in order.")
    r.task("trace_steps", check)
