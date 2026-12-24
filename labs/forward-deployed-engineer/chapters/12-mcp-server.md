:::step{type=story title="Everyone wants your tools"}
News travels inside a customer. By week four, Deccan Shield's IT team has heard about `get_policy`, and they have a
request. They already use an AI assistant for internal questions, and they would like it to look up policies too. The
call-centre team would like the same in their tool. And someone wants to try it from Claude Desktop.

You could write the tool three more times, once for each program, in each program's own format. Or you could offer it
**once**, in a standard way that all of them understand.

That standard exists: the **Model Context Protocol (MCP)**. An MCP **server** offers tools (and other things) over a
documented protocol; any MCP **client** (an assistant, an IDE, a chat app) can list them and call them. Anthropic's
FDE job postings name MCP servers among the things FDEs build for customers.

In this chapter Claimdesk becomes an MCP server with two tools. And because of what you saw in chapter 11, the second
tool answers "is this policy in force on this date?" with code. Whichever model asks, the answer is the same.

:::mission
Offer Claimdesk's policy lookup and an exact "in force" check as MCP tools, with errors the client can read and internals
it cannot.
:::
:::

:::step{type=concept title="Servers, clients and tools"}
MCP separates two roles:

| Role | What it is | Here |
|---|---|---|
| Server | a program that offers **tools** (functions), **resources** (data to read) and **prompts** | `server.py`: Claimdesk |
| Client | a program, usually inside an AI app, that connects to servers and lets its model use their tools | `try_server.py`, Deccan Shield's assistant, Claude Desktop |

They talk in **JSON-RPC** messages (a simple request and response format in JSON) over a **transport**:

- **stdio**: the client starts the server as a separate process and they talk over its standard input and output. This is
  what `try_server.py` does. Good for tools on one machine.
- **HTTP**: the server runs as a web service, for tools shared across a network.

When a client connects, it asks the server **which tools it has**. The server answers with each tool's name, description
and input schema, built from your Python code: the function name, its docstring and its type hints. That is why the
docstring matters so much: it is what every client shows to its model.

Check yourself: who runs `get_policy`, the client or the server? The server, in its own process, with its own database
access. The client only asks.

:::diagram{name="fde-mcp"}
One session between a client and Claimdesk's server, with the outputs you will see at the end of this chapter.
:::
:::

:::step{type=history title="One protocol, many tools"}
:::before{title="Before: every editor, every language"}
Before 2016, every code editor needed its own plugin for every programming language: autocomplete for Python in one
editor, again for Python in another, again for Go. M editors and N languages meant M x N plugins.
:::

In 2016 Microsoft published the **Language Server Protocol** (LSP): a language's tools run as one server, and any editor
that speaks the protocol can use it. M x N became M + N.

In November 2024, **Anthropic** introduced the **Model Context Protocol** as an open standard, explicitly inspired by LSP,
for connecting AI applications to tools and data. Its documentation compares it to a USB-C port: one connector, many
devices.

Think of this cable and socket: the same USB-C plug charges a phone, a laptop and a tablet, so a device maker builds one
socket and works with every cable. MCP aims for the same thing between AI apps and tools: Claimdesk builds one server,
and every MCP client can plug in.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-usbc.webp" alt="A close-up of a USB-C cable plug held just above the matching USB-C socket on the edge of a tablet." credit="Wikideas1" license="CC0" source="https://commons.wikimedia.org/wiki/File:USB-C_connector_and_receptacle.webp"}
A USB-C plug and socket: one shape for many devices.
:::

Other AI companies added support in 2025, and today servers exist for databases, ticketing systems, file stores
and much more.

:::solved
Write a tool once as an MCP server; every MCP client can use it.
:::

:::timeline
- **2016** Microsoft publishes the Language Server Protocol.
- **November 2024** Anthropic introduces MCP.
- **2025** Other major AI platforms add MCP support.
- **Today** Enterprises run MCP servers in front of their internal systems.
:::

:::funfact
LSP and MCP both use JSON-RPC 2.0, a specification from 2010 that fits on a few pages.
:::
:::

:::step{type=example title="Worked example: a tiny MCP server"}
This is only to read; it is not in your project. The official Python **SDK** (the library that the makers of MCP publish) makes
a server out of plain functions:

```python
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("library")

@mcp.tool()
def books_on_shelf(shelf: str) -> list[str]:
    """Titles on one shelf, like S-4."""
    return SHELVES.get(shelf, [])

if __name__ == "__main__":
    mcp.run()
```

- `MCPServer("library")` creates a server with a name clients will show.
- `@mcp.tool()` registers the function as a tool. Its **name** becomes the tool name, its **docstring** the description,
  its **type hints** the input schema (`shelf` is a string) and the output type.
- `mcp.run()` starts the server on stdio, waiting for a client.

From the client side (`mcp.client.Client`), listing and calling look like this:

```python
async with Client(StdioServerParameters(command="python", args=["server.py"])) as client:
    tools = (await client.list_tools()).tools
    result = await client.call_tool("books_on_shelf", {"shelf": "S-4"})
```

`async with` starts the server process, connects, and closes it at the end. `await` waits for each answer.
:::

:::step{type=predict title="Guess first"}
:::question
`try_server.py` starts the starter's `server.py` (no tools registered yet) and calls `get_policy`. What does it get?
:::
- [ ] The policy, because the function `_policy` is in the file
- [ ] A list of the functions in `server.py`, so that the client can choose one
- [x] An error, because the server offers no tool with that name
:::explain
A function is not a tool until you register it with `@mcp.tool()`. The client only sees what the server offers.
:::
:::

:::step{type=try title="A server with nothing to offer"}
```bash run
cd /workspace/12-mcp-server && python try_server.py
```

```text
Tool 'get_policy' failed: 'Unknown tool: get_policy'
get_policy {'policy_no': 'DS-POL-40185'} -> error=True Unknown tool: get_policy
Tool 'in_force' failed: 'Unknown tool: in_force'
in_force {'policy_no': 'DS-POL-40185', 'on': '2026-10-04'} -> error=True Unknown tool: in_force
...
```

You started only the client. It started `server.py` itself, talked to it, and stopped it at the end. Two programs write in
this terminal:

- `Tool 'get_policy' failed: ...` is the **server's** own log.
- `get_policy {...} -> error=True ...` is what the **client** received.

The server starts and answers, but it has no tools. Note the shape of a failure: the client did not crash. It got a result
with `is_error=True` and a message. That is how MCP reports problems.
:::

:::step{type=task task=mcp_tools title="Your turn: two tools over MCP"}
Write two functions in `server.py`, below the TODO, and offer both as tools, the way the library's server does:

| Tool | Takes | Gives back |
|---|---|---|
| `get_policy` | `policy_no`, a text | the policy as a dict; the helper `_policy` (line 12) reads it |
| `in_force` | `policy_no`, a text, and `on`, a date written `YYYY-MM-DD` | a bool: does the policy cover that day? |

The first day and the last day of a policy are covered too. DS-POL-40925 runs from 21 October 2025 to 20 October 2026:

| `on` | `in_force` |
|---|---|
| `2026-10-20` | true |
| `2026-10-26` | false |
| `2025-10-20` | false |

Dates written `YYYY-MM-DD` compare correctly as text (chapter 4). Give each function type hints, for what goes in and for what
comes back, and a docstring that tells a model what it gets and what the input looks like.

Leave unknown policies for the next task. The client in `try_server.py` starts your server and calls both tools:

```bash run
cd /workspace/12-mcp-server && python try_server.py
```

```text
tool get_policy: Looks up a Deccan Shield motor policy by number (like DS-POL-40185): holder, vehicle_reg, vehicle, start_date,
tool in_force: True when the policy covers the date `on` (YYYY-MM-DD): on or after start_date and on or before end_date.
get_policy {'policy_no': 'DS-POL-40185'} -> error=False {"policy_no":"DS-POL-40185","holder":"F. Shaikh","vehicle_reg":"MH12GH9012","vehicle":"car","start_date":"2026-04-01","end_date":"2027-03-31","sum_insured":650000,"deductible":2000}
in_force {'policy_no': 'DS-POL-40185', 'on': '2026-10-04'} -> error=False true
in_force {'policy_no': 'DS-POL-40925', 'on': '2026-10-26'} -> error=False false
...
```

The first two lines show the first line of **your** docstrings. The last call asks for a policy that does not exist: that is
the next task.

A mistake in `server.py` itself, such as a forgotten bracket, stops the server before it can answer. Then the client's last line
says so, and the server's own error stands above it. Read that one.

Press **Check**.
:::

:::step{type=concept title="Errors the client should see, and errors it should not" file="12-mcp-server/server.py" line="20-25"}
What should happen when someone asks for `DS-POL-99999`?

Returning `None` is the chapter 11 mistake again: the client's model gets nothing and may fill the gap. The answer must be
an **error result** with a useful message.

The SDK makes a deliberate distinction, and it is a security one. We gave the library's server two versions of its tool, and
asked both for a shelf that does not exist. The first one raises a `ToolError`, the second an ordinary `ValueError`:

```python
raise ToolError(f"No shelf {shelf}")
raise ValueError(f"No shelf {shelf} in /srv/library/shelves.db")
```

This is what the client received:

```text
books_on_shelf S-9 error= True ['Error executing tool books_on_shelf: No shelf S-9']
books_on_shelf_2 S-9 error= True ['Error executing tool books_on_shelf_2']
```

- **`ToolError`** means "a problem that the caller should know about". The client receives its message.
- The text of **any other exception** stays on the server, in its log. The client learns only that the tool failed. Such a
  text can hold a file path, as here, or SQL, or another customer's data, and none of that may leak to whoever is calling.

So raise `ToolError` for the problems that you expect and want the caller to read, and let everything else stay hidden.
:::

:::step{type=task task=tool_errors title="Your turn: clear errors for unknown policies"}
When a policy does not exist, both tools must send the client an error that it can read:

```text
No policy DS-POL-99999
```

with the number that was asked for. `_policy` returns `None` for such a number.

The last call in `try_server.py` asks for that policy. `2>/dev/null` leaves out the server's own log, and `tail -1` keeps
only the last line:

```bash run
cd /workspace/12-mcp-server && python try_server.py 2>/dev/null | tail -1
```

```text
get_policy {'policy_no': 'DS-POL-99999'} -> error=True Error executing tool get_policy: No policy DS-POL-99999
```

`error=True`, and a message that says what is wrong. Press **Check**. It asks `in_force` about an unknown policy too.
:::

:::step{type=try title="Claimdesk, as a server"}
```bash run
cd /workspace/12-mcp-server && python try_server.py
```

```text
tool get_policy: Looks up a Deccan Shield motor policy by number (like DS-POL-40185): holder, vehicle_reg, vehicle, start_date,
tool in_force: True when the policy covers the date `on` (YYYY-MM-DD): on or after start_date and on or before end_date.
get_policy {'policy_no': 'DS-POL-40185'} -> error=False {"policy_no":"DS-POL-40185","holder":"F. Shaikh","vehicle_reg":"MH12GH9012","vehicle":"car","start_date":"2026-04-01","end_date":"2027-03-31","sum_insured":650000,"deductible":2000}
in_force {'policy_no': 'DS-POL-40185', 'on': '2026-10-04'} -> error=False true
in_force {'policy_no': 'DS-POL-40925', 'on': '2026-10-26'} -> error=False false
Tool 'get_policy' failed: 'Error executing tool get_policy: No policy DS-POL-99999'
get_policy {'policy_no': 'DS-POL-99999'} -> error=True Error executing tool get_policy: No policy DS-POL-99999
```

Look at the first `in_force` line. DS-POL-40185 on 4 October 2026: **true**. That is Sunil's question from chapter 11, the
one that the older model answered wrongly with the dates in front of it. Here code answers, and the answer no longer
depends on which model asks. DS-POL-40925 ended on 20 October, so 26 October is **false**, also exact.

Now Deccan Shield's assistant, the call-centre tool and Claude Desktop can all use these two tools by connecting to one
server. Write once, use everywhere, with the exact checks living in one place.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the MCP SDK hide the message of an ordinary exception from the client?
:::
- [ ] The protocol allows only a few words for an error
- [x] An unexpected error can hold file paths, SQL or somebody's data
- [ ] The model would take the message for the answer
:::explain
Expected problems are raised as ToolError on purpose, with a message written for the caller. Everything else stays on
the server, in its logs.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What does an MCP client learn about a tool when it connects?
:::
- [x] Its name, its description and the shape of its input
- [ ] Its name and its Python code, so that the model can run it by itself
- [ ] Its name only; the model learns the rest by trying the tool
:::explain
The description is the docstring, and the shape of the input comes from the type hints. That is all a model sees, so a
precise docstring is the difference between a tool used well and a tool used wrongly.
:::
:::

:::step{type=deep-dive title="Go deeper: MCP servers at a customer"}
**Authentication.** A stdio server inherits the access of whoever starts it. An HTTP server shared across a network
needs proper authentication (the MCP specification describes OAuth-based authorization for remote servers).

**Check the input.** `on` is a text, and a client may send "4 October 2026". Compared as text with "2026-04-01", that gives
a wrong answer and no error. A production tool first reads the date with `date.fromisoformat(on)`, and raises a `ToolError`
that says which form it wants.

**Read before write.** Start with read-only tools. Tools that change things (pay, cancel, email a customer) need
confirmation steps and audit logs, and often a human (chapter 19).

**Resources and prompts.** MCP servers can also offer read-only data (for example the policy wording of chapter 10 as a
resource) and ready-made prompts, which clients can show in their menus.

**Treat tool results as data.** A client's model reads what your tools return. Never put text from a customer's email
into a tool description, and treat text from other servers as untrusted (the next chapters show why).
:::

:::step{type=recap}
You can now:

- explain MCP: servers offering tools, clients calling them, over stdio or HTTP;
- turn Python functions into MCP tools with `@mcp.tool()`, docstrings and type hints;
- return errors the caller can act on with `ToolError`, and know why other errors are hidden;
- move exact decisions, like "in force on this date", out of the model and into a tool.

Next, chapter 13: Friday of week five, the demo. Put extraction, the policy check and the rules together behind one web
endpoint.

:::photo{src="/lesson-images/forward-deployed-engineer/fde-12-notes.webp" alt="Handwritten notes about an MCP server: MCP lets any client use your tools. Name, docstring and type hints become the tool. The server runs the tool, the client asks. ToolError messages reach the client. Other errors stay hidden on the server. In force on 4 October: code said true." ai="true"}
One page of notes for this chapter.
:::
:::
