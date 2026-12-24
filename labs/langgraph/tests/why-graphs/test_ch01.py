from typing import TypedDict

import r


def test_first_graph():
    def check():
        from graph import build_graph
        g = build_graph()
        if g is None:
            return r.failed("first_graph", "build_graph() returned nothing. End it with a return of the compiled graph.")
        if not hasattr(g, "invoke"):
            return r.failed("first_graph", "build_graph() returned the builder, which cannot run. Compile it, and return what compile() gives you.")
        final = g.invoke({"text": "Brown water from the tap"})
        want = "kind dirty_water and a reply promising 4 hours"
        if "kind" not in final and "reply" not in final:
            return r.failed("first_graph", "The run ended without a kind and without a reply. Does a path lead from START through both nodes?", want, final)
        if "reply" not in final:
            return r.failed("first_graph", "The run stopped after classify: the state has a kind but no reply. Which edge leads from classify to write_reply?", want, final)
        if final.get("kind") != "dirty_water" or "4 hours" not in final["reply"]:
            return r.failed("first_graph", "The complaint should pass through classify first, then write_reply.", want, final)
        r.passed("first_graph", "Two nodes, three edges, one state: a complaint went in and came out classified with a reply.")
    r.task("first_graph", check)


class _Other(TypedDict, total=False):
    text: str


def _other_graph():
    """A graph whose nodes have other names: a list written by hand cannot know them."""
    from langgraph.graph import END, START, StateGraph
    names = ["listen", "look_up", "answer"]
    g = StateGraph(_Other)
    for n in names:
        g.add_node(n, lambda state: {"text": state["text"] + "."})
    for a, b in zip([START] + names, names + [END]):
        g.add_edge(a, b)
    return g.compile(), names


def test_trace_steps():
    def check():
        import graph
        from langgraph.pregel import Pregel
        if not hasattr(graph.build_graph(), "invoke"):
            return r.failed("trace_steps", "First build the graph (the task above).")
        want, streamed, real = ["classify", "write_reply"], [], Pregel.stream

        def watched(self, *args, **kwargs):
            streamed.append(1)
            return real(self, *args, **kwargs)
        Pregel.stream = watched
        try:
            got = graph.steps("Pipe burst near the school")
            got = list(got) if isinstance(got, (list, tuple)) else got
            if got == []:
                return r.failed("trace_steps", "steps() returned an empty list. Stream the graph and collect the name of every node that ran.", want, got)
            if got != want:
                return r.failed("trace_steps", "steps() should return a list with one name for each node that ran, in order. In the updates mode, the name is the key of each item.", want, got)
            if not streamed:
                return r.failed("trace_steps", "The two names are right, but they were not read from a run. Stream the graph and take the names from its updates.")
            other, names = _other_graph()
            asked, graph_of_learner = [], graph.build_graph
            graph.build_graph = lambda: asked.append(1) or other
            try:
                again = graph.steps("Pipe burst near the school")
            finally:
                graph.build_graph = graph_of_learner
            if asked and list(again) != names:
                return r.failed("trace_steps", "On a graph with other nodes, steps() still returned the old names. Read them from the updates of the run.", names, again)
        finally:
            Pregel.stream = real
        r.passed("trace_steps", "A graph is observable: every node reports when it has run, in order.")
    r.task("trace_steps", check)
