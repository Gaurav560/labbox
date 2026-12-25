import asyncio
import inspect
import json

import r
from fake_openai import Reply

# Another server with other tools: the client's check puts it in the place of the co-op's.
GATE = '''from fastmcp import FastMCP

mcp = FastMCP("gate")


@mcp.tool
def cart_fee(carts: int) -> int:
    """The gate fee in rupees for some carts."""
    return carts * 35


@mcp.tool
def gate_hours() -> str:
    """When the gate of the market is open."""
    return "06:00 to 20:00"


if __name__ == "__main__":
    mcp.run(show_banner=False)
'''


def test_mcp_server():
    def check():
        import coop_server
        from fastmcp import Client

        async def look():
            async with Client(coop_server.mcp) as client:
                tools = {t.name: t for t in await client.list_tools()}
                results = {name: (await client.call_tool(name, args)).content
                           for name, args in [("storage_cost", {"crates": 15, "days": 4}), ("mandi_price", {"crop": "onion"})] if name in tools}
                return tools, results

        tools, results = asyncio.run(look())
        missing = [n for n in ("mandi_price", "storage_cost") if n not in tools]
        if missing:
            wrong = [n for n in missing if type(getattr(coop_server, n, None)).__name__ == "StructuredTool"]
            if wrong:
                return r.failed("mcp_server", f"{wrong[0]} is a LangChain tool now, and the server knows nothing about it. It offers only what its own decorator marks, and that belongs to the mcp object.")
            if not tools:
                source = inspect.getsource(coop_server)
                why = (" What stands under the last if runs only when the file itself is started. fastmcp list, and Check, import it. Put the decorators above the functions." if "mcp.tool(" in source.partition("if __name__")[2] else
                       " The decorator has to belong to mcp, the object that is started in the last line of the file." if ".tool" in source and "mcp.tool" not in source else "")
                return r.failed("mcp_server", "the server starts, but it offers no tools." + why, "mandi_price and storage_cost", "nothing")
            other = [n for n in tools if n not in ("mandi_price", "storage_cost")]
            why = f" It offers {', '.join(other)}, a name that no client asks for: without a name of its own, a tool is called like its function." if other else ""
            return r.failed("mcp_server", f"the server does not offer {' and '.join(missing)} yet.{why}", "mandi_price and storage_cost", " and ".join(tools))
        for name in ("mandi_price", "storage_cost"):
            if not tools[name].description:
                return r.failed("mcp_server", f"{name} has no description any more. The text in triple quotes under its def line tells every client what the tool does. Bring it back.")
        for name, call, want in [("storage_cost", "storage_cost(crates=15, days=4)", 120), ("mandi_price", 'mandi_price(crop="onion")', coop_server.RATES["onion"])]:
            got = results[name][0].text if results[name] else "nothing"
            if got != str(want):
                return r.failed("mcp_server", f"a client called {call}, and the result is not right.", want, got)
        r.passed("mcp_server", "The co-op's tools as an MCP server: any MCP client, in any language, can use them now.")
    r.task("mcp_server", check)


def test_mcp_agent(fake, tmp_path, monkeypatch):
    def check():
        import client
        server = tmp_path / "gate_server.py"
        server.write_text(GATE)
        monkeypatch.setattr(client, "SERVER", server)
        fake.script = lambda b: Reply.tool("cart_fee", {"carts": 3}) if len(fake.chat_requests) == 1 else Reply("Rs 105 at the gate.")
        question = "What do 3 carts pay at the gate?"
        call = client.ask_over_mcp(question)
        if not inspect.isawaitable(call):
            return r.failed("mcp_agent", "ask_over_mcp must stay an async function, because main.py starts it with asyncio.run.")
        got = asyncio.run(call)
        if got is None:
            return r.failed("mcp_agent", "ask_over_mcp gives back None: the return is missing.")
        if not isinstance(got, (tuple, list)) or len(got) != 2:
            return r.failed("mcp_agent", "ask_over_mcp gives back two things: the list of the tools' names, and the answer.", "(names, answer)", type(got).__name__)
        names, answer = got
        if not isinstance(names, (list, tuple)):
            return r.failed("mcp_agent", "the first thing that ask_over_mcp gives back is a list of names.", "a list", type(names).__name__)
        if any(not isinstance(n, str) for n in names):
            return r.failed("mcp_agent", "the list holds the tools themselves. Give back their names.", "a list of texts", type(names[0]).__name__)
        if not names:
            return r.failed("mcp_agent", "the list of names is empty. Open the connection to the server in SERVER, and ask the adapter for its tools.", "['cart_fee', 'gate_hours']", names)
        if set(names) & {"mandi_price", "storage_cost"}:
            return r.failed("mcp_agent", "these names belong to coop_server.py, but this check put another server into SERVER. Take the server from SERVER and the names from the tools it lists.", "['cart_fee', 'gate_hours']", names)
        if sorted(names) != ["cart_fee", "gate_hours"]:
            return r.failed("mcp_agent", "the names are not the names of the server's tools.", "['cart_fee', 'gate_hours']", names)
        if not fake.chat_requests:
            return r.failed("mcp_agent", "the model was never asked. Build an agent and run it with the question.")
        first = fake.chat_requests[0]
        if sorted(fake.tool_names(first)) != ["cart_fee", "gate_hours"]:
            return r.failed("mcp_agent", "the model did not get the server's tools. Give them to the agent.", "cart_fee, gate_hours", ", ".join(fake.tool_names(first)) or "no tools")
        if not any(client.SYSTEM in text for text in fake.texts(first, "system")):
            return r.failed("mcp_agent", "the agent does not have the system prompt in SYSTEM.")
        if question not in fake.texts(first, "user"):
            return r.failed("mcp_agent", "the model did not get the member's question.", question, fake.texts(first, "user") or "nothing")
        if len(fake.chat_requests) > 2:
            return r.failed("mcp_agent", "the agent ran twice for one question, and both runs are paid for. Keep the result of the one run in a variable.", 1, 2)
        results = [m["content"] for m in fake.chat_requests[-1]["messages"] if m["role"] == "tool"]
        if "105" not in json.dumps(results):
            return r.failed("mcp_agent", "the model asked for cart_fee, and the result of the server did not come back to it.", "105", results or "nothing")
        if not isinstance(answer, str):
            return r.failed("mcp_agent", "the answer is the text of the last message, not the message or the whole result.", "Rs 105 at the gate.", type(answer).__name__)
        if answer != "Rs 105 at the gate.":
            return r.failed("mcp_agent", "the answer is not the text of the last message.", "Rs 105 at the gate.", answer)
        r.passed("mcp_agent", "Navin used tools from another program that it had never seen, through one protocol.")
    r.task("mcp_agent", check)
