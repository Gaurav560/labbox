import asyncio
import json

import r


async def session(fn):
    from mcp.client import Client
    import server
    async with Client(server.mcp) as client:
        return await fn(client)


def test_mcp_tools():
    def check():
        tools = asyncio.run(session(lambda c: c.list_tools())).tools
        names = sorted(t.name for t in tools)
        if names != ["get_policy", "in_force"]:
            return r.failed("mcp_tools", "Offer both functions as tools: put @mcp.tool() above get_policy and in_force.", ["get_policy", "in_force"], names)
        if any(len((t.description or "").strip()) < 20 for t in tools):
            return r.failed("mcp_tools", "Give each tool a docstring: it is the description every MCP client shows and every model reads.")

        async def calls(c):
            a = await c.call_tool("get_policy", {"policy_no": "DS-POL-40185"})
            b = await c.call_tool("in_force", {"policy_no": "DS-POL-40185", "on": "2026-10-04"})
            d = await c.call_tool("in_force", {"policy_no": "DS-POL-40925", "on": "2026-10-26"})
            edges = [(on, want, await c.call_tool("in_force", {"policy_no": "DS-POL-40925", "on": on})) for on, want in
                     (("2026-10-20", "true"), ("2025-10-21", "true"), ("2025-10-20", "false"), ("2026-10-21", "false"))]
            return a, b, d, edges
        a, b, d, edges = asyncio.run(session(calls))
        if a.is_error or "MH12GH9012" not in a.content[0].text:
            return r.failed("mcp_tools", "get_policy over MCP should return the policy (vehicle MH12GH9012).", "the policy", a.content[0].text if a.content else a)
        said = lambda res: res.content[0].text.strip().lower() if res.content else ""
        if {said(b), said(d)} - {"true", "false"} and not b.is_error and not d.is_error:
            return r.failed("mcp_tools", "in_force gives back a bool, True or False, so that a program can use it too. Its type hint is -> bool.", "true or false", said(b))
        if said(b) != "true" or said(d) != "false":
            return r.failed("mcp_tools", "in_force answers whether the policy covers that day. DS-POL-40185 covers 2026-10-04. DS-POL-40925 ended on 2026-10-20, so "
                            "2026-10-26 is outside.", ("true", "false"), (said(b), said(d)))
        for on, want, res in edges:
            if said(res) != want:
                return r.failed("mcp_tools", f"DS-POL-40925 runs from 2025-10-21 to 2026-10-20, both days included. in_force on {on} should be {want}.", want, said(res))
        r.passed("mcp_tools", "Two of Claimdesk's abilities, offered through one standard protocol: any MCP client can use them.")
    r.task("mcp_tools", check)


def test_tool_errors():
    def check():
        async def calls(c):
            return (await c.call_tool("get_policy", {"policy_no": "DS-POL-99999"}),
                    await c.call_tool("in_force", {"policy_no": "DS-POL-99999", "on": "2026-10-01"}))
        a, b = asyncio.run(session(calls))
        for name, res in (("get_policy", a), ("in_force", b)):
            text = res.content[0].text if res.content else ""
            if "Unknown tool" in text:
                return r.failed("tool_errors", f"The server does not offer {name} yet. That is the first task of this chapter: do that one first.", f"a tool named {name}", text)
            if not res.is_error:
                return r.failed("tool_errors", f"{name} for an unknown policy answered as if it worked ({text!r}). Raise a ToolError with the message No policy DS-POL-99999.",
                                "an error result", text)
            if "No policy DS-POL-99999" not in text:
                return r.failed("tool_errors", f"{name}'s error reached the client as {text!r}: a plain exception is hidden. Raise ToolError, whose message the client sees.",
                                "...No policy DS-POL-99999", text)
        r.passed("tool_errors", "The client learns exactly what was wrong; anything unexpected stays hidden instead of leaking your internals.")
    r.task("tool_errors", check)
