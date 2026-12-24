:::step{type=story title="Tools for every app, not only Navin"}
The co-op's tools live inside Navin's Python code. Now others want them: the manager's desktop AI assistant, a
volunteer's coding assistant, maybe next year a WhatsApp bot written by a different team in a different language.
Copying `mandi_price` and `storage_cost` into each would mean three copies to keep correct when a rate or a charge
changes.

The **Model Context Protocol** (MCP) solves this. A **protocol** is an agreed way for two programs to talk. With MCP,
the co-op runs its tools as an **MCP server**, and any **MCP client** (an AI app, a code editor, an agent) can list and call
them. You write the tools once, with **FastMCP**, and Navin becomes one client among many.

:::mission
Serve the co-op's tools as an MCP server with FastMCP, then give Navin the server's tools through LangChain's MCP adapter.
:::
:::

:::step{type=history title="One protocol instead of N times M integrations"}
:::before{title="Every app, every tool, its own glue"}
With N AI applications and M tools, each pair needed its own integration code: N times M pieces of glue, each written
differently.
:::

Developer tools had the same problem with programming languages until Microsoft published the **Language Server
Protocol** in **2016**: one protocol between editors and language tools. On **25 November 2024** Anthropic published the
**Model Context Protocol**, built on the same idea for AI: a server offers tools (and other things, such as documents), and
any client can use them. Five days later, on 30 November, Jeremiah Lowin released **FastMCP**, which makes a server out of
plain Python functions. Its first version became part of the official Python library of MCP in January 2025.

During 2025 MCP came to ChatGPT, Gemini, Microsoft Copilot and many code editors. In **December 2025** Anthropic gave it to a
foundation under the Linux Foundation, so that no single company owns it. The protocol is still changing. This chapter uses its
version of **28 July 2026**, and FastMCP takes care of the details.

:::solved
**Write a tool once, use it everywhere.** N plus M pieces instead of N times M. With 3 apps and 4 tools that is 7 pieces
instead of 12.
:::

:::timeline
- **2016** Language Server Protocol.
- **2024** MCP and FastMCP, both in November.
- **2025** ChatGPT, Gemini and Copilot use MCP. A foundation takes it over.
- **2026** The version of the protocol that this chapter uses.
:::
:::

:::step{type=concept title="A server in a few lines" file="21-mcp/bus_server.py" line="4-14"}
The bus stand knows one thing that every assistant would like to know: when the next bus leaves. `bus_server.py` is finished. It
makes a server out of one function:

```python
mcp = FastMCP("bus-stand")


@mcp.tool
def next_bus(stop: str) -> str:
    """The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits."""
    return "14:20"


if __name__ == "__main__":
    mcp.run()
```

- `FastMCP("bus-stand")` makes a server. It has a name, and no tools yet.
- `@mcp.tool` offers the function below it as a tool of **this** server. It looks like chapter 12's `@tool`, on purpose: the
  name, the docstring and the type hints become the tool's description, as before. The difference is who can call it.
  `@tool` makes a tool for an agent in the same program. `@mcp.tool` offers it to every program that speaks MCP.
- `mcp.run()` starts the server. The line above it means: only if this file is started as a program, and not if another file
  imports something from it.

You do not start the server yourself. The **client** starts it, as a second program, and the two talk over the server's
standard input and output. This way is called **stdio**. FastMCP has a small client for the terminal. It starts a server,
lists its tools, and stops it again:

```bash run
cd /workspace/21-mcp && fastmcp list bus_server.py
```

```text
[12/23/26 23:47:27] INFO     Starting MCP server 'bus-stand'    transport.py:295
                             with transport 'stdio'
Tools (1)

  next_bus(stop: str) -> str
    The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits.
```

The line with INFO is a message of the server. The rest is what the client learned: the name, the types and the description. It
has never seen the Python code.

(If you start a server by hand, with `python bus_server.py`, it shows a large banner and then nothing more happens. It waits
for a client. Press **Ctrl+D** once to end it.)

There are two ways to reach a server:

| Transport | How a client reaches the server | Use it for |
|---|---|---|
| **stdio** | the client starts the server as a second program on the same computer | tools on one computer (this chapter) |
| **Streamable HTTP** | the server runs as a web service and has an address | tools that many clients share over a network |
:::

:::step{type=task task=mcp_server title="Your turn: the co-op's MCP server" file="21-mcp/coop_server.py" line="8-16"}
`coop_server.py` has a server and the co-op's two functions, but the server does not know them. Offer both as tools.

| A client | The server's answer |
|---|---|
| asks which tools there are | `mandi_price` and `storage_cost`, each with its description |
| calls `storage_cost` for 15 crates and 4 days | 120 |

The usual slip: `@tool` from chapter 12. It makes a LangChain tool, and the server knows nothing about it.

See it work before you press Check. The client for the terminal lists your tools, then calls one of them. (Before each of the two
answers you also see the INFO line of the server.)

```bash run
cd /workspace/21-mcp && fastmcp list coop_server.py && fastmcp call coop_server.py storage_cost crates=15 days=4
```

```text
Tools (2)

  mandi_price(crop: str) -> int
    Today's mandi rate in rupees per quintal. crop is onion, tomato or grapes.

  storage_cost(crates: int, days: int) -> int
    The cold storage charge in rupees for some crates kept some days (Rs 2 per crate per day).

{
  "result": 120
}
```

Press **Check**.
:::

:::step{type=concept title="What the two programs say to each other" file="21-mcp/coop_server.py" line="1-20"}
MCP is not magic. The two programs send each other lines of text, and every line is one message in JSON. We put a small
recorder between a client and `coop_server.py`. Here are two questions and two answers, shortened. (We left out the fields that
only name the programs and the version of the protocol, and the second tool.)

The client asks for the tools:

```json
{"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
```

The server answers:

```json
{"jsonrpc": "2.0", "id": 2, "result": {"tools": [
  {"name": "storage_cost",
   "description": "The cold storage charge in rupees for some crates kept some days (Rs 2 per crate per day).",
   "inputSchema": {"type": "object", "properties": {"crates": {"type": "integer"}, "days": {"type": "integer"}},
                   "required": ["crates", "days"]}}]}}
```

Then a client calls it, and gets the result:

```json
{"jsonrpc": "2.0", "id": 3, "method": "tools/call",
 "params": {"name": "storage_cost", "arguments": {"crates": 15, "days": 4}}}
```

```json
{"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": "120"}], "isError": false}}
```

You know most of this. A name, a description and a JSON schema is what the model gets in chapter 10. A name and arguments is what
the model sends back. So a client has little to translate, and that is why MCP and agents fit together. The rules for such
messages, with a number for every question and the same number in its answer, are older than MCP. They are called
**JSON-RPC**.

One rule follows from this. On stdio, the server's **standard output is the line to the client**. Nothing else may be written
there. Everything for people goes to **standard error**, the second output that every program has: the banner, the INFO line, and
your own messages when you look for a mistake (`print("here", file=sys.stderr)`). FastMCP is careful here. We put a plain `print`
into a tool, and it was sent to standard error for us. We put one at the top of the file, before the server runs, and the
client complained about a line that it could not read. Do not count on such help: other servers and clients can stop there.
:::

:::step{type=concept title="A client, and the words async and await" file="21-mcp/bus_client.py" line="7-19"}
Now the other side. LangChain can be a client. Its `MCPAdapter` connects to a server and makes LangChain tools out of the
server's tools. `bus_client.py` is finished, and uses no model at all:

```bash run
cd /workspace/21-mcp && python bus_client.py
```

```text
the server offers: next_bus | The time of the next bus to the Lasalgaon market. stop is the village where the farmer waits.
the result: [{'type': 'text', 'text': '14:20', 'id': 'lc_2d094750-7492-49f5-b606-3dc56e86be24'}]
the next bus: 14:20
```

(In your terminal more lines come first, all of them on standard error: a warning that `langchain.mcp` is still in **beta**,
which means that its names may change, and the server's banner.)

This is the part that does the work:

```python
async def ask_the_bus_stand(stop: str) -> str:
    async with MCPAdapter(SERVER) as adapter:
        tools = await adapter.list_tools()
        ...
        result = await tools[0].ainvoke({"stop": stop})
        ...
```

Two words are new, `async` and `await`. A client asks **another** program and has to wait for it, maybe for a second, maybe
longer if the server is far away. Python has a kind of function that can wait without blocking everything else:

- `async def` makes such a function. If you call it, it does not run yet. You only get a call that is ready to start, a
  **coroutine**.
- `await` in front of the call starts it, waits, and gives you the result. If you forget it, you hold the coroutine and not the
  tools, and the next line that uses them fails, for example with `'coroutine' object is not iterable`.
- `async with` is a `with` whose opening and closing can wait. Here it opens the connection, and starts the server.
- `asyncio.run(...)` starts the first async function from ordinary code. It stands in the last line of `bus_client.py`, and
  for your task in `main.py`.

`SERVER` is a `Path`, and a Path tells the adapter to start this file. (An address, a text that begins with `https://`, would
connect it to a server on the network.) The tools are LangChain tools, with one difference to chapter 12: they have to wait, so
you use `ainvoke` in place of `invoke`. And the result is a list of blocks, like the message with a photo in chapter 14, because
an MCP tool can also send pictures. The text is in the first block.

:::diagram{name="lc-mcp"}
The next task as a picture: two programs, and what goes from one to the other. The values are from a real run.
:::
:::

:::step{type=task task=mcp_agent title="Your turn: tools from the server" file="21-mcp/client.py" line="11-14"}
`ask_over_mcp(question)` gives back an empty list and an empty answer. Make it start the co-op's server, and let Navin answer the
question with the tools that the server offers.

- The server is in `SERVER`. Use this name. Check puts another server there, with other tools, and your code has to work with
  it too.
- Navin is an agent, as in chapter 11: `openai:ai-chat`, the tools, and `SYSTEM` as its instructions.
- Give back two things: a list with the **names** of the server's tools, and the text of Navin's last message.

| Call | Gives |
|---|---|
| `ask_over_mcp("... storing 15 crates for 4 days cost?")` | `(["mandi_price", "storage_cost"], "... ₹120 ...")` |

Two usual slips. The agent has to wait for its tools, so it is run with `await agent.ainvoke(...)`. With plain `invoke` it stops
with `StructuredTool does not support sync invocation`. And each tool has a `name`: the list should hold the names, not the
tools.

See it work before you press Check:

```bash run
cd /workspace/21-mcp && python main.py
```

Press **Check**.
:::

:::step{type=try title="Two tools from another program"}
A real run (your words will differ):

```text
$ python main.py
tools from the server: ['mandi_price', 'storage_cost']
Grapes are ₹4,600 per quintal today. Storing 15 crates for 4 days costs ₹120.
```

(Before these two lines you see the beta warning, the server's banner and its INFO line, all on standard error.)

Look at `client.py` again: it contains no tool of the co-op, not even their names. `MCPAdapter` started `coop_server.py` as a
second program and asked for its tools. Then the model asked for them, and the server worked out both numbers: ₹4,600 from its
table, and ₹120 from 15 × 4 × 2.

The manager's desktop assistant could use the same server. And when the storage charge changes, one line changes, in one
file.

**How long does the server live?** The block with `async with` says how long you need the connection, so do your work inside
it. The adapter is forgiving: we called a tool after the block, and it still worked. The server itself ended only with the whole
program.
:::

:::step{type=predict title="Guess first"}
:::question
Your server runs over stdio, and you want it to tell you what it is doing. Where should it write its messages?
:::
- [ ] On standard output, with a plain `print(...)`
- [ ] Into the result of the tool, where the client can read them
- [x] On standard error, or into a file
:::explain
On stdio, standard output is the line between the two programs, and only MCP messages belong on it. The banner and the INFO line of
FastMCP are on standard error too. That is why you see them, and the client does not mind.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does a client need, so that it can use a server over stdio?
:::
- [x] The file or the command that starts it
- [ ] The Python functions of the server, copied into the client
- [ ] The web address under which the server is running
:::explain
The client starts the server itself and talks to it over its standard input and output. It learns the names of the tools, their
descriptions and their types by asking. An address is what you need for a server over HTTP.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Navin, the manager's assistant and a volunteer's assistant all use the co-op's server. The storage charge goes up from 2 to 3
rupees. What has to change?
:::
- [ ] The system prompt of each of the three assistants
- [x] One line in `coop_server.py`
- [ ] The tool in each assistant, because each has its own copy
:::explain
The code of the tool is only in the server. The assistants know its name, its description and its types, and ask the server for
every result. When the server is started the next time, all three get the new charge.
:::
:::

:::step{type=deep-dive title="Go deeper: MCP in production"}
**HTTP servers.** `mcp.run(transport="http")` serves the same tools as a web service, and a client connects with an address,
`MCPAdapter("http://127.0.0.1:8000/mcp")`. Then it is an API on a network. It has to know who is asking (the page
"Authentication" in LangChain's MCP documentation), and it needs a limit on the number of calls.

**Only the tools you need.** A server may offer many tools. Give an agent only those it needs: fewer tools, fewer wrong
choices, and fewer tokens spent on tool descriptions.

**Tools that change data.** A booking tool on a server can be called by any client. So check its arguments on the server, not
in the client.

**Servers of other people.** The descriptions of a server's tools go to your model, and their results too. A bad server can put
instructions into them. Connect Navin only to servers whose owner you trust.
:::

:::step{type=recap}
You can now:

- explain MCP and why one protocol beats N times M integrations;
- write an MCP server with FastMCP and `@mcp.tool`;
- read the messages that a client and a server send each other;
- use a server's tools from a LangChain agent with `MCPAdapter`, `async` and `await`;
- keep a stdio server's standard output clean.

That ends Part 4. Next, chapter 22: middleware, the hooks that make an agent production-ready.

:::photo{src="/lesson-images/langchain/lc-21-notes.webp" alt="Handwritten notes about MCP: MCP lets AI apps list and call tools from a server. Write a tool once with FastMCP; every MCP client can use it. Over stdio, the client starts the server and talks through stdin and stdout. Never print to stdout in a stdio server: log to stderr. Run the agent inside async with MCPAdapter, then the server stops. Our answer: 4600 and 120, computed by the server." ai="true"}
One page of notes for this chapter. (One detail has changed since it was drawn: the server does not stop at the end of the
block, but with your program.)
:::
:::
