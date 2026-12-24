import os
import shutil
import tempfile

import r
from fake_openai import Reply

PLAN = "1. Station Road: replace the main."


BOARD_FILES = ("complaints_2025.csv", "crews.md", "pipes.csv")


def _data_copy() -> str:
    """A fresh copy of the board's three files in a folder of its own, with a private file next to it that no agent may
    read. The learner's own plan.md stays behind: this check looks for a plan that the planner has just written."""
    outside = tempfile.mkdtemp()
    root = os.path.join(outside, "data")
    os.mkdir(root)
    for file in BOARD_FILES:
        shutil.copy(os.path.join("data", file), root)
    with open(os.path.join(outside, "private.txt"), "w") as f:
        f.write("a private file")
    return root


def _tool_results(state) -> list[str]:
    return [r.text(m) for m in state["messages"] if m.type == "tool"]


def test_deep_agent(fake, monkeypatch):
    def check():
        import planner
        name = "deep_agent"
        fake.reset()
        monkeypatch.setattr(planner, "ANALYST", {**planner.ANALYST, "tools": []})  # its tools are the other task
        root = _data_copy()
        private = os.path.join(os.path.dirname(root), "private.txt")
        jobs = [("read_file", {"file_path": private}), ("write_file", {"file_path": "/plan.md", "content": PLAN}),
                ("read_file", {"file_path": "/pipes.csv"}), ("read_file", {"file_path": "/complaints_2025.csv"})]

        def script(body):
            done = sum(m.get("role") == "tool" for m in body["messages"])
            return Reply.tool(*jobs[done]) if done < len(jobs) else Reply("The plan is in /plan.md.")
        fake.script = script
        try:
            agent = planner.build_agent(root)
            if agent is None:
                return r.failed(name, "build_agent makes the planner, but does not give it back. The last line needs return.", "a planner", "None")
            state = agent.invoke({"messages": [("user", "Prepare the plan.")]})
        except AttributeError as e:
            if "'str' object has no attribute" in str(e):
                return r.failed(name, "subagents is a list, also with one helper. Put the analyst's dict into square brackets.", "a list with one dict", "the dict itself")
            if "type object 'str' has no attribute" in str(e):
                return r.failed(name, "backend is not a path in quotes. It is an object, made with FilesystemBackend, and the path goes into its brackets.", "a FilesystemBackend", "a text")
            raise
        read_private, _, pipes, complaints = _tool_results(state)
        first = fake.chat_requests[0]
        helpers = " ".join(t["function"]["description"] for t in first.get("tools", []) if t["function"]["name"] == "task")
        if "a private file" in read_private:
            return r.failed(name, "The files are on the disk, but the planner can leave its folder: the check gave it a path outside, and it could read the file there. "
                            "Virtual mode keeps it inside.", "a file outside the folder is refused", "the planner read it")
        plan = os.path.join(root, "plan.md")
        if not os.path.exists(plan):
            if "/plan.md" in (state.get("files") or {}):
                return r.failed(name, "The planner has written its plan, but only into the state of the run. No file is on the disk. "
                                "The planner needs a backend for its files.", "plan.md in the folder root", "plan.md only in the state")
            return r.failed(name, "The planner writes its plan, but not into the folder that build_agent was given. Use root, not a fixed folder: "
                            "the check works in a folder of its own.", "plan.md in the folder root", "no plan.md there")
        if "Station Road" not in pipes:
            return r.failed(name, "The planner should find the board's files at the top of its folder, as /pipes.csv.", "the register of the pipes", pipes[:200])
        if "data-analyst" not in helpers:
            return r.failed(name, "The planner's files are in place, but it has nobody to give work to: the data-analyst is not among its helpers.",
                            "a helper named data-analyst", "only the general-purpose helper that every deep agent has")
        if "2025-0" in complaints:
            return r.failed(name, "The planner can read the raw complaints now. Keep the argument permissions in the call.", "permission denied", complaints[:120])
        if planner.PLANNER not in " ".join(fake.texts(first, "system")):
            return r.failed(name, "The planner no longer gets its instruction. Keep the argument system_prompt in the call.", "PLANNER at the start of every request", "not there")
        r.passed(name, "The planner can give work to the analyst, and its files are the real files of its folder, and no others.")
    r.task("deep_agent", check)


def test_analyst_subagent(fake):
    def check():
        import planner
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend
        name = "analyst_subagent"
        fake.reset()
        tools = planner.ANALYST.get("tools")
        if tools is not None and not isinstance(tools, (list, tuple)):
            return r.failed(name, "The value of tools is a list, also when there is only one tool in it.", "a list", f"a {type(tools).__name__}")
        if any(isinstance(t, str) for t in tools or []):
            return r.failed(name, "The list should hold the tool itself, not its name in quotes.", "the function count_complaints", repr(tools))
        seen = {}

        def script(body):
            results = fake.texts(body, "tool")
            if "task" in fake.tool_names(body):  # the planner
                return Reply("Done.") if results else Reply.tool("task", {"description": "How many leaks did Station Road have?", "subagent_type": "data-analyst"})
            seen["tools"] = fake.tool_names(body)
            if "count_complaints" not in seen["tools"]:
                return Reply("I cannot count.")
            if results:
                seen["result"] = results[-1]
                return Reply("Station Road had 41 leaks.")
            return Reply.tool("count_complaints", {"street": "Station Road", "kind": "leak"})
        fake.script = script
        create_deep_agent(model=planner.model(), system_prompt="Ask the data-analyst.", subagents=[planner.ANALYST],  # this task does not depend on the other one
                          backend=FilesystemBackend(root_dir=_data_copy(), virtual_mode=True)).invoke({"messages": [("user", "Count.")]})
        if "result" not in seen:
            why = ("Its dict needs one more key." if tools is None else "The list under tools is empty." if not tools else
                   "The list under tools has another tool in it, not count_complaints.")
            return r.failed(name, f"The analyst got the question, but it cannot count. {why}", "count_complaints among the analyst's tools", ", ".join(seen.get("tools", [])) or "no tools")
        if "Station Road, leak: 41" not in seen["result"]:
            return r.failed(name, "count_complaints ran, but its answer is not the one for the leaks on Station Road.", "Station Road, leak: 41", seen["result"][:200])
        r.passed(name, "The planner asked, and the analyst counted with Python: 41 leaks on Station Road.")
    r.task("analyst_subagent", check)
