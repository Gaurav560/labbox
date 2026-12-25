import r
from fake_openai import Reply


class ToolCallRequest:  # a stand-in with the name that LangChain's own one has
    def __init__(self, name, args):
        self.tool_call = {"name": name, "args": args, "id": "call_1", "type": "tool_call"}


def test_tool_errors(fake):
    def check():
        from agent import on_tool_error
        for error, request in [(ValueError("The co-op has no rate for garlic."), ToolCallRequest("mandi_price", {"crop": "garlic"})),
                               (ValueError("A booking needs at least 1 crate."), ToolCallRequest("book_storage", {"crates": 0}))]:
            name = request.tool_call["name"]
            want, got = f"{name} failed: {error}", on_tool_error(error, request)
            if got == want:
                continue
            case = f"{name} stopped with a ValueError, a member's mistake."
            if got is None:
                return r.failed("tool_errors", f"{case} The model should read about it, but your function gives back None.", want, got)
            if not isinstance(got, str):
                return r.failed("tool_errors", f"{case} Give back a text for the model.", want, type(got).__name__)
            if r.without_f(got):
                return r.failed("tool_errors", f"{case} {r.NO_F.capitalize()}", want, got)
            if str(error) not in got:
                return r.failed("tool_errors", f"{case} The error's own text says what is wrong, and it is missing in yours.", want, got)
            if name not in got:
                return r.failed("tool_errors", f"{case} The text should begin with the name of the tool that failed. It is in request.tool_call.", want, got)
            return r.failed("tool_errors", f"{case} The text should be the tool's name, the word failed, a colon, a space, and the error's own text.", want, got)
        for error in (KeyError("db_password"), ConnectionError("db.internal:5432 refused the connection"), RuntimeError("no space left in /srv/coop")):
            kind = type(error).__name__
            try:
                got = on_tool_error(error, ToolCallRequest("mandi_price", {"crop": "onion"}))
            except type(error):
                return r.failed("tool_errors", f"for a {kind} your function itself stops with an error. Give back None: then the middleware lets the {kind} stop the run.")
            if got is None:
                continue
            if str(error).strip("'") in str(got):
                return r.failed("tool_errors", f"a {kind} is an internal error, and the model and the member can read its details now. Give back None for it.", "None", got)
            return r.failed("tool_errors", f"a {kind} is an internal error, and it should stop the run. Only None does that. With any text, even an empty one, the run goes on.", "None", repr(got))
        r.passed("tool_errors", "A member's mistake becomes a message that the model can explain. An internal error stops the run and stays private.")
    r.task("tool_errors", check)


def ask(text):
    return {"messages": [{"role": "user", "content": text}]}


def thread(name):
    return {"configurable": {"thread_id": name}}


def test_limits_and_summaries(fake, monkeypatch):
    def check():
        import agent as own

        def on_tool_error(error, request):
            return "no rate for this crop"
        on_tool_error.__qualname__ = "on_tool_error"  # the name a learner reads when the function is called too early
        monkeypatch.setattr(own, "on_tool_error", on_tool_error)  # a finished one: this task does not depend on the other
        try:
            agent = own.navin_agent()
        except ValueError as e:
            if "values to unpack" in str(e):
                return r.failed("limits_and_summaries", "trigger and keep are pairs in round brackets: the word messages, a comma and a number. One of them has another form now.")
            raise
        if other := r.no_agent(agent):
            return r.failed("limits_and_summaries", f"navin_agent() gives back {other}.")
        if getattr(agent, "checkpointer", None) is None:
            return r.failed("limits_and_summaries", "the agent has lost its checkpointer, and with it the conversation that should be summarised. Bring the line checkpointer=InMemorySaver() back: the middleware comes beside it.")

        # 1. A tool's error
        fake.script = lambda b: Reply.tool("mandi_price", {"crop": "garlic"}) if len(fake.chat_requests) == 1 else Reply("We do not trade garlic.")
        try:
            agent.invoke(ask("What is the garlic rate?"), thread("a"))
        except ValueError:
            return r.failed("limits_and_summaries", "mandi_price stopped with a ValueError, and the whole run stopped with it. The middleware for tool errors is not in the list.")
        seen = fake.texts(fake.chat_requests[-1], "tool")
        if seen != ["no rate for this crop"]:
            return r.failed("limits_and_summaries", "a tool failed, and the model did not get the text of your on_tool_error. Give this function to ToolErrorMiddleware.", "no rate for this crop", seen)

        first = fake.chat_requests[0]
        lost = [what for what, there in (("SYSTEM as its instructions", own.SYSTEM in " ".join(fake.texts(first, "system"))), ("the tool mandi_price", "mandi_price" in fake.tool_names(first)),
                                         ("the tool storage_cost", "storage_cost" in fake.tool_names(first))) if not there]
        if lost:
            return r.failed("limits_and_summaries", f"Navin has lost something that it had before: {' and '.join(lost)}. The middleware comes beside the other settings, not in their place.")

        # 2. A model that asks for a tool again and again. A summary is a model call too, but one without tools.
        fake.script = lambda b: Reply.tool("storage_cost", {"crates": 1, "days": 1}) if b.get("tools") else Reply("The member asks for a price.")
        try:
            agent.invoke(ask("What does 1 crate cost for 1 day?"), thread("b"))
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ == "ModelCallLimitExceededError":
                return r.failed("limits_and_summaries", "at the limit the run stopped with an error. The member should get a message instead. exit_behavior decides that.")
            if "the check ended this run" in str(e):
                return r.failed("limits_and_summaries", "a model that asks for a tool again and again is never stopped. After 80 calls Check gave up. The limit for model calls is not in the list.")
            raise
        calls = [b for b in fake.chat_requests if b.get("tools")]
        if len(calls) != 5:
            return r.failed("limits_and_summaries", "a model that asks for a tool again and again should be stopped after 5 calls.", 5, len(calls))

        # 3. A long conversation. Before the answer to question n the thread holds 2n - 1 messages.
        summarised, after = [], []

        def script(b):
            if not b.get("tools"):
                summarised.append(question)
                return Reply("The member grows onions.")
            if summarised and not after:
                after.append(len([m for m in b["messages"] if m["role"] != "system"]) - 1)
            return Reply("Understood.")
        fake.script = script
        for question in range(1, 9):
            answer = agent.invoke(ask(f"This is question {question}."), thread("c"))["messages"][-1].content
            if "thread limit" in answer:
                return r.failed("limits_and_summaries", f"question {question} of a normal conversation was refused, because all calls of the conversation were counted. run_limit counts the calls for one question, and thread_limit counts them for ever.", "run_limit=5", answer)
        if not summarised:
            return r.failed("limits_and_summaries", "a member asked 8 questions, the thread holds 16 messages, and nothing was summarised. The list has no middleware for summaries, or its trigger or its keep is missing. (Without keep, the newest 20 messages stay, so there is nothing to summarise yet.)")
        other = next((b.get("model") for b in fake.chat_requests if b.get("model") != "ai-chat"), None)
        if other:
            return r.failed("limits_and_summaries", "the summary should come from the model of the lab. The first argument of SummarizationMiddleware is openai:ai-chat.", "ai-chat", other)
        held = 2 * summarised[0] - 1
        if held < 8:
            return r.failed("limits_and_summaries", "the first summary came too early. trigger says from how many messages on.", "from 8 messages on", f"at {held} messages")
        if held > 9:
            return r.failed("limits_and_summaries", "the first summary came too late. trigger says from how many messages on.", "from 8 messages on", f"at {held} messages")
        if after[0] != 4:
            return r.failed("limits_and_summaries", "behind the summary the wrong number of messages was kept. keep says how many of the newest ones stay as they are.", 4, after[0])
        r.passed("limits_and_summaries", "An error explained, a runaway stopped after 5 calls, a long conversation summarised: three lines of middleware.")
    r.task("limits_and_summaries", check)
