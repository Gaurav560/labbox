import json

import r
from fake_openai import Reply


def test_parallel_branches():
    def check():
        from graph import build_parallel
        try:
            g = build_parallel()
        except ValueError as e:
            if "entrypoint" not in str(e):
                raise
            return r.failed("parallel_branches", "No edge leaves START yet, so the graph cannot begin. Both lookups should start the run.")
        want = "step 1: both lookups; step 2: assign"
        try:
            final = g.invoke({"street": "Station Road"})
        except KeyError as e:
            if e.args[0] not in ("zone", "past"):
                raise
            return r.failed("parallel_branches", f"assign ran before both lookups were done (KeyError: {e}). It needs the zone and the history, so it comes after the two of them.")
        steps = [(e["step"], e["payload"]["name"]) for e in g.stream({"street": "Station Road"}, stream_mode="debug") if e["type"] == "task"]
        shown = "; ".join(f"step {n}: {name}" for n, name in steps)
        for name in ("zone_lookup", "history_lookup", "assign"):
            if name not in [n for _, n in steps]:
                why = "assign waits for both lookups: does an edge lead to each of them, and from both to assign?" if name == "assign" else "Does an edge lead to it?"
                return r.failed("parallel_branches", f"{name} never ran. {why}", want, shown)
        when = {name: n for n, name in steps}
        if when["zone_lookup"] != when["history_lookup"]:
            return r.failed("parallel_branches", "The two lookups ran one after the other. Let both start the run, so that they share a step.", want, shown)
        if [n for _, n in steps].count("assign") != 1 or when["assign"] <= when["zone_lookup"]:
            return r.failed("parallel_branches", "assign should run once, after both lookups are done.", want, shown)
        if final.get("plan") != "South zone crew and a survey of the old main (repeated complaints)":
            return r.failed("parallel_branches", "assign needs the zone and the history.", "South zone crew and a survey of the old main (repeated complaints)", final.get("plan"))
        other = g.invoke({"street": "Tilak Nagar"}).get("plan")
        if other != "East zone crew":
            return r.failed("parallel_branches", "The plan for Tilak Nagar is not right. assign builds it from what the two lookups found for this street.", "East zone crew", other)
        # An edge that is missing here does no harm yet, because both branches are one node long.
        before = {e.source for e in g.get_graph().edges if e.target == "assign"}
        for name in ("zone_lookup", "history_lookup"):
            if name not in before and name not in g.builder.branches:
                return r.failed("parallel_branches", f"The plan is right, but only by luck: no edge leads from {name} to assign, so assign does not wait for it. "
                                "As soon as that lookup needs one step more, assign runs without its result. Join both of them to assign.",
                                "zone_lookup and history_lookup lead to assign", f"only {', '.join(sorted(before)) or 'nothing'} leads to assign")
        r.passed("parallel_branches", "Two lookups in the same step, and assign waits for both: fan out, then join.")
    r.task("parallel_branches", check)


def test_evaluator_loop(fake):
    def check():
        from langgraph.graph import END
        from graph import MAX_DRAFTS, build_notice_loop, next_step
        fake.reset()  # forget what a line at the bottom of the file asked while it was loaded
        cases = [(True, 1, END, "A good notice ends the loop, whichever draft it is."),
                 (False, 1, "write_notice", "A notice that is not good yet goes back to its writer."),
                 (False, MAX_DRAFTS - 1, "write_notice", f"The ceiling is {MAX_DRAFTS} drafts, so after draft {MAX_DRAFTS - 1} one more is allowed."),
                 (False, MAX_DRAFTS, END, f"After {MAX_DRAFTS} drafts the loop ends, even when the notice is still not good."),
                 (True, MAX_DRAFTS, END, "A good notice ends the loop, whichever draft it is.")]
        for good, drafts, want, message in cases:
            got = r.way(next_step(r.state(next_step, good=good, drafts=drafts, facts="", draft="", feedback="Well done." if good else "")))  # only good decides
            if got != want:
                if got is None:
                    message += " Here next_step returned nothing: this case needs a return too."
                elif got == "END" and want == END:
                    message = "next_step returned the text \"END\", and no node has that name. END is a name that graph.py imports from langgraph.graph: return it without quotes."
                return r.failed("evaluator_loop", f"good={good}, drafts={drafts}: {message}", r.node(want), r.node(got))
        other = r.with_constant("graph.py", "MAX_DRAFTS", 2)
        if other:
            got = r.way(other.next_step(r.state(other.next_step, good=False, drafts=2, facts="", draft="", feedback="Add the date.")))
            if got != END:
                return r.failed("evaluator_loop", "Check set MAX_DRAFTS to 2, and after two drafts the loop still went on. Compare drafts with MAX_DRAFTS, not with a number of your own.", "END", r.node(got))
        grades = iter([{"good": False, "feedback": "Add the end time."}, {"good": True, "feedback": ""}])
        fake.script = lambda b: Reply(json.dumps(next(grades))) if b.get("response_format") else Reply(f"draft {len(fake.chat_requests)}")
        final = build_notice_loop().invoke({"facts": "Old Market, Thursday, 10 to 16"}, {"recursion_limit": 20})
        if final.get("drafts") != 2 or not final.get("good"):
            return r.failed("evaluator_loop", "Rejected once, then accepted: there should be exactly 2 drafts.", 2, final.get("drafts"))
        writes = [b for b in fake.chat_requests if not b.get("response_format")]
        if "Add the end time." not in " ".join(fake.texts(writes[-1], "user")):
            return r.failed("evaluator_loop", "The second draft should be written with the grader's feedback. Does write_notice still send it?")
        r.passed("evaluator_loop", "A writer, a grader and a loop with a ceiling: rewritten once with the feedback, then accepted.")
    r.task("evaluator_loop", check)
