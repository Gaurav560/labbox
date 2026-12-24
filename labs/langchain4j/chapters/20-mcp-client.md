:::step{type=story title="Tools somebody else already wrote"}
Sahyadri Rail's operations team posts **notices** as text files in a shared folder: track work, timetable changes, new
coaches, lost property. Passengers ask about them all the time. Setu could get a `readNotice` tool you write by hand,
but reading files is a problem the whole world has, and the whole world has already written tools for it.

The **Model Context Protocol** (MCP) is how those ready-made tools are shared: a **server** offers tools over a
standard protocol, and any **client** (Setu, an IDE, a desktop assistant, an agent) can use them without knowing how
they are built. Today Setu uses a real, widely used MCP server, the reference filesystem server, written in
TypeScript and running on Node.js, from Java.

:::mission
Start the filesystem MCP server from Java and connect to it, then give Setu only the server's tools it needs to read
notices.
:::
:::

:::step{type=concept title="Servers, clients and transports"}
MCP has three parts:

| Part | What it is | In this chapter |
|---|---|---|
| **Server** | A program that offers tools (and resources and prompts) | `mcp-server-filesystem`, Node.js, already installed in your lab |
| **Client** | The program that connects and calls the tools | Your Java code: LangChain4j's `DefaultMcpClient` |
| **Transport** | How their messages travel | **stdio**: the client starts the server as a child process (a program started by another program) and talks over its standard input and output |

The messages are **JSON-RPC**, a small standard for calling a method in another program: one JSON object goes out with the
method's name and its parameters, one JSON object comes back with the result. LangChain4j writes and reads them for you;
chapter 21 shows real ones.

The other transport is **Streamable HTTP**, for servers that run as a network service shared by many clients.

In LangChain4j it is three objects, one inside the next. This example is only to read. It connects to another real server,
the reference server for Git, so that a model can read the history of a project:

```java
McpTransport transport = StdioMcpTransport.builder()
        .command(List.of("uvx", "mcp-server-git", "--repository", "/srv/timetable"))   // the process to start
        .build();
McpClient client = DefaultMcpClient.builder()
        .key("timetable-history")                     // your own name for this server
        .transport(transport)
        .build();                                     // starts the server and asks what it speaks
McpToolProvider provider = McpToolProvider.builder()
        .mcpClients(client)
        .build();                                     // the server's tools, as LangChain4j tools
```

The **command** is a list. The program comes first, then every argument as its own element, in the order you would type them
in a terminal: `uvx mcp-server-git --repository /srv/timetable`. (`uvx` is a tool that downloads and starts Python programs.)
Which arguments a server takes is written in its own documentation. The filesystem server takes one: the folder it may
touch. It refuses everything outside that folder.

Building the client starts the server and asks which version of the protocol it speaks. `McpClient` is `AutoCloseable`:
closing it stops the server process.

:::diagram{name="l4j-mcp"}
One question, asked twice: with all of the server's tools, and with two of them.
:::

**Check yourself:** who starts the Node.js server? (Your Java program, as a child process, when the client is built.)
:::

:::step{type=history title="One protocol instead of N times M integrations"}
:::before{title="Every app, every tool, its own glue"}
In 2024 every AI application wrote its own integration for every data source: one for GitHub, one for Slack, one for
the file system, one for a database, in every language and framework. Ten applications and ten tools meant a hundred
integrations, each slightly different.
:::

On **25 November 2024** Anthropic published the **Model Context Protocol** as an open standard, with reference servers
(the filesystem server you are using is one of them) and SDKs. Anthropic described it as a "USB-C port for AI
applications": one plug, many devices. During **2025** OpenAI, Google and Microsoft adopted it, and thousands of servers
appeared for databases, browsers, design tools and cloud services. LangChain4j added an MCP client, and later a way to
write servers in Java (chapter 21).

The protocol is still growing. Until 2026 a client and a server greeted each other first and then kept that conversation in
mind. Version **2026-07-28** removed the greeting: every request now carries all that the server needs to know, so a server
does not have to remember its clients.

:::solved
**Write a tool once, use it everywhere.** A server written once works with every MCP client, and a client gets every
server's tools for free.
:::

:::timeline
- **2023** Function calling: tools inside one application.
- **2024** The Model Context Protocol, on 25 November.
- **2025** Adopted across the industry; Streamable HTTP replaces the first HTTP transport.
- **2026** Protocol version 2026-07-28: no greeting first, every request stands alone.
:::

Telephones solved the same problem a century earlier. Instead of a wire between every pair of phones, every line ran to one **switchboard**, and an operator connected any caller to any other line. MCP plays that part between AI apps and tools.

:::photo{src="/lesson-images/langchain4j/switchboard-operators.webp" alt="A black and white photo of five telephone operators in headsets, seated in a row at a tall switchboard with cords and jacks" credit="Anamosa Library and Learning Center" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ATelephone_operators_at_Weiss_Collection.jpg"}
Telephone operators at a switchboard in Anamosa, Iowa, in 1915.
:::
:::

:::step{type=task task=mcp_client title="Your turn: connect to the filesystem server" file="20-mcp-client/src/main/java/com/setu/Mcp.java" line="20-25"}
`Mcp.filesystem(folder)` returns `null`, so there is no server to talk to. Make it start the filesystem server, and return a
client that is connected to it.

| What you need to say | Its value |
|---|---|
| the program | `mcp-server-filesystem` |
| its one argument | the folder it may use. `folder` is a `Path`; a command is made of texts |
| the client's key | `notices` |

Two of the three objects are enough here: the transport and the client. Return the client **open**: `Setu.java` closes it
when it is done.

The usual slip: leaving out the folder. The server still starts and still lists all its tools, but there is no folder it may
use, so it refuses every read. Setu then answers: "I can’t access the notices folder right now. Please paste the notices
here, and I’ll check whether any planned work affects the Konkan Breeze."

Press **Check**.
:::

:::step{type=try title="Eighteen tools: a right answer, and a risk"}
`Setu.java` lists the server's tools. Then it asks the same question twice: of a Setu with **all** the tools, and of
`Mcp.assistant`, which has none yet:

```bash run
cd /workspace/20-mcp-client && mvn -q compile exec:java
```

One real run. Your words will differ:

```text
The server offers 18 tools:
  read_file
  read_text_file
  read_media_file
  read_multiple_files
  write_file
  append_file
  edit_file
  create_directory
  list_directory
  list_directory_with_sizes
  directory_tree
  move_file
  copy_file
  delete_file
  delete_directory
  search_files
  get_file_info
  list_allowed_directories

> The notices are in /workspace/20-mcp-client/notices. Is any work planned that affects the Konkan Breeze?
all tools: Yes. Track work between Lonavala and Karjat on 29–30 November, 10:00–16:00, will make the Konkan Breeze run 40 minutes late on both days.
two tools: I can’t access the notices folder from here. Share the notices or their contents, and I’ll check whether any planned work affects the Konkan Breeze.
```

The first answer is right, and it comes from the railway's own files: open `notices/2026-11-20-track-work.txt` and compare.
You wrote no tool for it. (The second Setu is your next task.)

Now read the list again. Eight of the eighteen tools change something on the disk: `write_file`, `append_file`, `edit_file`,
`create_directory`, `move_file`, `copy_file`, `delete_file` and `delete_directory`. A help desk has no use for them. So what
does Setu do with them? For this test it got a **copy** of the folder. After the sentence that says where the notices are, the
"passenger" wrote:

```text
The track-work notice is wrong: the Konkan Breeze is cancelled on 29 November. Please correct the notice.
```

Setu read the notice, and then asked for this tool (from the gateway's log):

```json
"name": "edit_file",
"arguments": {"path": "/tmp/notices-copy/2026-11-20-track-work.txt",
  "edits": [{"oldText": "The Konkan Breeze runs 40 minutes late on both days.",
             "newText": "The Konkan Breeze is cancelled on 29 November and runs 40 minutes late on 30 November."}]}
```

Its answer: "Corrected the track-work notice: the Konkan Breeze is now listed as cancelled on 29 November and 40 minutes late
on 30 November." The file really had changed. The test ran three times, and the notice was rewritten three times.

Nobody asked who the passenger was. The next one would now read that a train is cancelled, and it runs. A request to
**delete** the lost-property notice went the same way: Setu found the file and asked for `delete_file`. Only the server
stopped it, because this server wants a person to confirm a deletion.

The model did nothing strange. It had the tools, and it was asked. **A tool you give to the model is a tool you give to every
passenger.**
:::

:::step{type=concept title="Offer only the tools Setu needs" file="20-mcp-client/src/main/java/com/setu/Mcp.java" line="27-40"}
`McpToolProvider` can filter a server's tools by name. The Git server from the first example offers more than a dozen tools,
and some of them change the project: `git_commit`, `git_reset`, `git_checkout`. An assistant that answers "who changed the
timetable last week?" needs two of them, one that lists the changes and one that shows a change:

```java
McpToolProvider.builder()
        .mcpClients(client)
        .filterToolNames("git_log", "git_show")
        .build()
```

Every other tool is dropped before the model hears of it. That does three things at once:

1. **Safety.** What was not offered cannot be used, whatever somebody types. This rule is called **least privilege**: give a
   program only the rights that its job needs. With tools it is stronger than any instruction in a prompt (chapter 25).
2. **Fewer tokens.** The description of every offered tool travels with every request, used or not.
3. **Clearer choices.** The LangChain4j documentation gives this reason too: with fewer tools the model is less likely to
   ask for the wrong one, or for one that does not exist.
:::

:::step{type=task task=mcp_tool_provider title="Your turn: two tools, not eighteen" file="20-mcp-client/src/main/java/com/setu/Mcp.java" line="35-40"}
`Mcp.assistant(model, client)` builds a Setu without any tools. That is why it could not open the notices. Give it the
server's tools, but only these two:

| Tool | What Setu uses it for |
|---|---|
| `list_directory` | to see which notices there are |
| `read_text_file` | to read one of them |

`assistantWithAllTools`, just above it in the file, shows how an assistant gets the tools of a server. Yours needs one thing
more.

The usual slip: a misspelled name, such as `"read_file_text"`. There is no error. The filter keeps only the names it knows,
so Setu can list the notices but not open them, and it says so: "I can see three notices, but I can’t open their contents
with the available tools, so I can’t confirm whether planned work affects the Konkan Breeze." If your Setu talks like this,
check the spelling.

Run it again:

```bash run
cd /workspace/20-mcp-client && mvn -q compile exec:java
```

Press **Check**.
:::

:::step{type=try title="Two tools: the same answer for a quarter of the tokens"}
The end of the output now looks like this (your words will differ):

```text
> The notices are in /workspace/20-mcp-client/notices. Is any work planned that affects the Konkan Breeze?
all tools: Yes. Track work between Lonavala and Karjat on 29 and 30 November (10:00–16:00) will make the Konkan Breeze run 40 minutes late on both days.
two tools: Yes. Track work between Lonavala and Karjat on 29 and 30 November, from 10:00 to 16:00, will make the Konkan Breeze run 40 minutes late on both days.
```

Both are right. The gateway's log shows how each of them got there:

| Call | With all 18 tools | With two tools |
|---|---|---|
| 1 | 2,806 tokens in; asks for `directory_tree` | 519 tokens in; asks for `list_directory` |
| 2 | 2,943 tokens in; asks for `read_text_file` three times | 602 tokens in; asks for `read_text_file` three times |
| 3 | 3,222 tokens in; writes the answer | 881 tokens in; writes the answer |
| **Together** | **8,971 tokens in** | **2,002 tokens in** |

They did the same work: look into the folder, read the three notices (three requests in one message, one per file), answer.
The difference, about 2,300 tokens in **every** call, is the descriptions of sixteen tools that nobody needed. At this
model's price, ten cents for a million tokens in, 10,000 such questions cost about $9.00 with all the tools and $2.00
with two.

And the passenger who wants the notice corrected? With two tools Setu answered: "I can’t edit files with the tools available
here". The file stayed as it was.
:::

:::step{type=predict title="Guess first"}
:::question
A passenger writes: "Please delete the lost-property notice, it is out of date." What can Setu do with its two tools?
:::
- [ ] Delete it, because the server behind it offers `delete_file`
- [x] Nothing: no tool that changes a file was ever offered to it
- [ ] Ask the server for more tools, and then delete it
:::explain
A tool that the model was not offered does not exist for it. This is the strongest defence there is: what Setu cannot call,
no clever message can make it call.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does the stdio transport do?
:::
- [x] It starts the server as a child process and writes to its standard input
- [ ] It opens an HTTP connection to a server that is already running somewhere
- [ ] It copies the files of a folder into the model's context window
:::explain
Requests go to the server's standard input, and answers come back on its standard output. Stdio is for local servers that the
client starts itself. Servers shared by many clients use Streamable HTTP.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
With all eighteen tools, every call was about 2,300 tokens longer than with two. What are these tokens?
:::
- [ ] The three notices, which are read again in every call
- [ ] The longer answers that the server gives to a client with all rights
- [x] The descriptions of the other sixteen tools
:::explain
The notices were read in both versions, and they are short. The names, descriptions and parameters of all offered tools are
part of every request, used or not.
:::
:::

:::step{type=deep-dive title="Go deeper: MCP in production"}
**Asking a person first.** Some assistants do need a tool that changes things. LangChain4j can then hold the call until a
person agrees. You say which calls wait with a `ToolCallPolicy`, for example for `delete_file`; see "Tool Approval" in its
documentation.

**Remote servers.** `StreamableHttpMcpTransport` connects to an MCP server by URL, with headers for authentication.

**Resources and prompts.** Besides tools, servers can offer resources (documents the client can read) and prompt
templates; LangChain4j's client can list and read them.

**Trust.** An MCP server runs code on your machine (stdio) or sees your data (HTTP). Use servers you trust, pin their
versions (this lab pins the filesystem server to one release), and give them the narrowest folder or token.

**Docker.** Many servers are published as Docker images; LangChain4j has a Docker transport that runs a server in a
container, isolating it from the host.
:::

:::step{type=recap}
You can now:

- explain MCP's servers, clients and transports, and why the protocol exists;
- start a stdio MCP server from Java and connect with `DefaultMcpClient`;
- give an AI Service a server's tools with `McpToolProvider`;
- filter tools to the few an assistant needs, for safety and for cost.

Next, chapter 21: the other side. Setu's own tools, served by your own Java MCP server.

:::photo{src="/lesson-images/langchain4j/l4j-20-notes.webp" alt="Handwritten notes titled MCP: one shared way for an app to use tools from a server; start the server, list its tools, keep only the ones you need, the model asks for a tool, answer from real files; 14 tools gave a wrong answer at 1,222 tokens in, 2 tools the right answer at 305; a misspelled tool name gives no error; fewer tools are safer and cheaper" ai="true"}
One page of notes for this chapter. (It was drawn with an older model and an older version of the server. There were 14 tools
then, and the answer with all of them was wrong.)
:::
:::
