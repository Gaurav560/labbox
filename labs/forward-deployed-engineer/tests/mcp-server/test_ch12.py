import asyncio
import inspect
import re

import r


async def session(fn):
    from mcp.client import Client
    import server
    async with Client(server.mcp) as client:
        return await fn(client)


def test_mcp_tools():
    def check():
        import server
        tools = {t.name: t for t in asyncio.run(session(lambda c: c.list_tools())).tools}
        if "get_policy" not in tools or "in_force" not in tools:
            return r.failed("mcp_tools", "Offer both functions as tools: put @mcp.tool() above get_policy and in_force.", ["get_policy", "in_force"], sorted(tools))
        for name, inputs in (("get_policy", ["policy_no"]), ("in_force", ["policy_no", "on"])):
            text = (tools[name].description or "").strip()
            if not text:
                return r.failed("mcp_tools", f"Give {name} a docstring: it is the description every MCP client shows and every model reads.")
            if len(text) < 20 and len(re.findall(r"[^\W_]+", text)) < 3:
                return r.failed("mcp_tools", f"The docstring of {name} is only {text!r}. A model chooses its tools by this text: say what comes back and what the input looks like.")
            found = list(tools[name].input_schema.get("properties", {}))
            if set(inputs) - set(found):
                return r.failed("mcp_tools", f"{name} takes {' and '.join(inputs)}. The clients send these names, so the parameters must have them.", inputs, found)
            given = inspect.signature(getattr(server, name, lambda: None)).parameters
            bare = [i for i in inputs if i in given and given[i].annotation is inspect.Parameter.empty]
            if bare:
                return r.failed("mcp_tools", f"Give {' and '.join(bare)} of {name} a type hint, like policy_no: str. Without one, the SDK only guesses what a client may send.",
                                f"{', '.join(inputs)} with type hints", str(inspect.signature(getattr(server, name))))

        async def calls(c):
            a = await c.call_tool("get_policy", {"policy_no": "DS-POL-40185"})
            b = await c.call_tool("in_force", {"policy_no": "DS-POL-40185", "on": "2026-10-04"})
            d = await c.call_tool("in_force", {"policy_no": "DS-POL-40925", "on": "2026-10-26"})
            edges = [(on, want, await c.call_tool("in_force", {"policy_no": "DS-POL-40925", "on": on})) for on, want in
                     (("2026-10-20", "true"), ("2025-10-21", "true"), ("2025-10-20", "false"), ("2026-10-21", "false"))]
            return a, b, d, edges
        a, b, d, edges = asyncio.run(session(calls))
        if a.is_error or "MH12GH9012" not in a.content[0].text:
            return r.failed("mcp_tools", "get_policy over MCP should return the whole policy, with all fields that _policy reads (its vehicle is MH12GH9012).", "the policy",
                            a.content[0].text if a.content else a)
        if callable(own := getattr(server, "get_policy", None)):  # the function itself, as another part of the program would call it
            data = own("DS-POL-40185")
            data = asyncio.run(data) if inspect.isawaitable(data) else data
            if isinstance(data, (str, list, tuple)):
                return r.failed("mcp_tools", f"get_policy gives back {r.KINDS[type(data)]}. The task asks for the policy as a dict, so that a program can read each field: the dict that "
                                "_policy gives you.", "a dict", repr(data)[:200])
            if inspect.signature(own).return_annotation is inspect.Signature.empty:
                return r.failed("mcp_tools", "Give get_policy a type hint for what comes back too: -> dict. The type hints of a tool are what others know about it.",
                                "get_policy(policy_no: str) -> dict", f"get_policy{inspect.signature(own)}")
        said = lambda res: res.content[0].text.strip().lower() if res.content else ""
        if {said(b), said(d)} - {"true", "false"} and not b.is_error and not d.is_error:
            return r.failed("mcp_tools", "in_force gives back a bool, True or False, so that a program can use it too. Its type hint is -> bool.", "true or false", said(b))
        value = (b.structured_content or {}).get("result")
        if not b.is_error and not isinstance(value, bool):
            return r.failed("mcp_tools", f"The client gets only the text {said(b)!r} from in_force, not a yes or no that a program can use. Give back a bool, and say so with the "
                            "type hint -> bool.", "True or False, a bool", f"the text {said(b)!r}")
        if said(b) != "true" or said(d) != "false":
            return r.failed("mcp_tools", "in_force answers whether the policy covers that day. DS-POL-40185 covers 2026-10-04. DS-POL-40925 ended on 2026-10-20, so "
                            "2026-10-26 is outside.", ("true", "false"), (said(b), said(d)))
        if len({said(res) for _, _, res in edges}) == 1:
            return r.failed("mcp_tools", f"DS-POL-40925 runs from 2025-10-21 to 2026-10-20, and in_force says {said(edges[0][2])} for the days inside and outside of that. Does your "
                            "code compare the day `on` that came in, and not another one?", "true, true, false, false", ", ".join(said(res) for _, _, res in edges))
        for on, want, res in edges:
            if said(res) != want:
                return r.failed("mcp_tools", f"DS-POL-40925 runs from 2025-10-21 to 2026-10-20, both days included. in_force on {on} should be {want}.", want, said(res))
        short = [name for name in ("get_policy", "in_force") if len((tools[name].description or "").strip()) < 20]
        r.passed("mcp_tools", "Two of Claimdesk's abilities, offered through one standard protocol: any MCP client can use them."
                 + (f" One thing to improve: the docstring of {' and '.join(short)} is very short. A model chooses its tools by this text, so say what comes back "
                    "and what the input looks like." if short else ""))
    r.task("mcp_tools", check)


def message(text) -> str:
    """The learner's own message, without the words that the library puts in front of it."""
    return text.partition(": ")[2] if text.startswith("Error executing tool") else text


def says_it(said, number) -> bool:
    """The number that was asked for, and a word that says no: as good as the task's own words, which are No policy <number>."""
    return (number in said and "validation error" not in said.lower()
            and re.search(r"\b(no|not|none|never|nothing|nobody|zero|unknown|invalid|bad|(?<!went )wrong|missing|without|unavailable|cannot|cant|(do|does|is)nt|404|\w+n['\u2019]t)\b|can['\u2019]t\b",
                          said, re.I) is not None)


def test_tool_errors():
    def check():
        own = ""  # the learner's own words, when they are others than the task's
        async def calls(c):
            return [(name, number, await c.call_tool(name, {"policy_no": number, **more})) for number in ("DS-POL-99999", "DS-POL-12345")
                    for name, more in (("get_policy", {}), ("in_force", {"on": "2026-10-01"}))]
        for name, number, res in asyncio.run(session(calls)):
            text = res.content[0].text if res.content else ""
            if "Unknown tool" in text:
                return r.failed("tool_errors", f"The server does not offer {name} yet. That is the first task of this chapter: do that one first.", f"a tool named {name}", text)
            if not res.is_error:
                return r.failed("tool_errors", f"{name} for an unknown policy answered as if it worked ({text!r}). Raise a ToolError with the message No policy {number}.",
                                "an error result", text)
            if f"No policy {number}" in text:
                continue
            if says_it(message(text), number):
                own = own or message(text)
            else:
                if text.strip() == f"Error executing tool {name}":
                    why = "a plain exception is hidden. Raise ToolError, whose message the client sees."
                elif number not in text:
                    why = f"the client asked for {number}. Put the number that was asked for into the message: No policy {number}."
                else:
                    why = f"the client can read it, but it does not say that there is no such policy. The words of the task are: No policy {number}."
                return r.failed("tool_errors", f"{name}'s error reached the client as {text!r}: {why}", f"...No policy {number}", text)
        r.passed("tool_errors", "The client learns exactly what was wrong; anything unexpected stays hidden instead of leaking your internals."
                 + (f" One thing to tidy up: your message is {own!r}, and the task has the words No policy DS-POL-99999. Both say the same." if own else ""))
    r.task("tool_errors", check)
