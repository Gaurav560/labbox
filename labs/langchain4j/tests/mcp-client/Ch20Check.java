package com.setu.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Mcp;

import dev.langchain4j.agent.tool.ToolExecutionRequest;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.model.openai.OpenAiChatModel;

class Ch20Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static Path notices() throws Exception {
        Path dir = Files.createTempDirectory("notices");
        Files.writeString(dir.resolve("track-work.txt"), "Track work near Karjat on Sunday.");
        return dir;
    }

    @Test
    void mcpClient() {
        R.task("mcp_client", () -> {
            Path dir = notices();
            McpClient client;
            try {
                client = Started.get(() -> Mcp.filesystem(dir), 80, null);
            } catch (Exception e) {
                Throwable why = R.cause(e);
                boolean silent = e instanceof Started.Ended || String.valueOf(e).contains("Timeout") || String.valueOf(why).contains("Cannot run program");
                String ran = Started.command == null ? R.shortError(why) : Started.command.replace("\"node\" \"/opt/node/bin/", "\"").replace(dir.toString(), "<the folder>");
                R.fail("mcp_client", silent
                        ? "The server did not start, or never answered. Check the command: a list with the program mcp-server-filesystem and the folder (as text), each as its own element."
                        : "Mcp.filesystem did not make a client: " + R.stopped(e) + ". A client needs a transport that starts the server, and its key.",
                        "\"mcp-server-filesystem\" \"<the folder>\"", ran.length() > 200 ? ran.substring(0, 200) + "..." : ran);
                return;
            }
            if (client == null) {
                R.fail("mcp_client", "Mcp.filesystem returned null. First build a transport that starts the server, then a client that uses the transport.");
                return;
            }
            int offered;
            String notice = "nothing";
            try (client) {
                List<String> names;
                try {
                    names = client.listTools().stream().map(t -> t.name()).toList();
                } catch (IllegalStateException e) {
                    R.fail("mcp_client", "The client that filesystem returned is closed already. A try (...) block closes its client when the block ends. Build the client without one: Setu.java closes it when it is done.",
                            "an open client", R.shortError(e));
                    return;
                }
                offered = names.size();
                if (!"notices".equals(client.key())) {
                    R.fail("mcp_client", "The client is connected, but it has another key. The key is the client's name inside your program: give it to the client's builder.", "notices", client.key());
                    return;
                }
                if (!names.contains("list_directory") || !names.contains("read_text_file")) {
                    R.fail("mcp_client", "The client connected, but not to the filesystem server: its tools are " + names + ".", "list_directory, read_text_file, ...", names.toString());
                    return;
                }
                try {
                    notice = client.executeTool(ToolExecutionRequest.builder().id("1").name("read_text_file")
                            .arguments("{\"path\": \"" + dir.resolve("track-work.txt") + "\"}").build()).resultText();
                } catch (RuntimeException e) {
                    notice = R.shortError(e);
                }
                if (!notice.contains("Track work near Karjat on Sunday.")) {
                    R.fail("mcp_client", "The server started and offers " + offered + " tools, but it may not read the folder that filesystem was given. Its command needs that folder, the parameter folder as text, as a second element.",
                            "Track work near Karjat on Sunday.", notice);
                    return;
                }
                String allowed;
                try {
                    allowed = client.executeTool(ToolExecutionRequest.builder().id("2").name("list_allowed_directories").arguments("{}").build()).resultText();
                } catch (RuntimeException e) {
                    allowed = "";
                }
                // one folder on each line; the client hands on the server's structured answer, so the line ends are still written as \\n
                List<String> more = allowed.replace("\\n", "\n").replaceAll("[\"{}]", "").lines().map(String::strip).filter(l -> l.startsWith("/") && !l.equals(dir.toString())).toList();
                if (!more.isEmpty()) {
                    R.fail("mcp_client", "The server reads the notices, but it may use more than the folder that filesystem was given. It has tools that write, move and delete files, so its command names that one folder and no other.",
                            dir.toString(), String.join(", ", more));
                    return;
                }
            }
            R.pass("mcp_client", "Your Java program started a Node.js server and read a file through it, over MCP: " + offered + " tools, none written by you.");
        });
    }

    @Test
    void mcpToolProvider() {
        R.task("mcp_tool_provider", () -> {
            Path dir = notices();
            FAKE.reset();
            FAKE.script = body -> FAKE.chatRequests.size() == 1
                    ? FakeOpenAi.Reply.tool("list_directory", "{\"path\": \"" + dir + "\"}")
                    : FakeOpenAi.Reply.text("There is track work near Karjat on Sunday.");
            var model = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            McpClient client = dev.langchain4j.mcp.client.DefaultMcpClient.builder().key("notices")
                    .transport(dev.langchain4j.mcp.client.transport.stdio.StdioMcpTransport.builder()
                            .command(List.of("mcp-server-filesystem", dir.toString())).build()).build();
            try (client) {
                String got;
                try {
                    got = Mcp.assistant(model, client).chat("Any notices?");
                } catch (RuntimeException e) {
                    List<String> offered = FAKE.chatRequests.isEmpty() ? List.of() : FakeOpenAi.tools(FAKE.chat(0));
                    if (offered.isEmpty()) {
                        R.fail("mcp_tool_provider", "The model asked for list_directory, but Setu has none of the server's tools, so LangChain4j stopped. Give the builder a tool provider made from the client, as assistantWithAllTools does. (If yours has one: the filter dropped both names, because the server does not know them. Compare the spelling.)");
                    } else {
                        R.fail("mcp_tool_provider", "The model asked for list_directory, to see which notices there are, but Setu does not have that tool, so LangChain4j stopped. The filter keeps only names that the server knows, and drops every other name without an error: compare both names.",
                                "[list_directory, read_text_file]", offered.toString());
                    }
                    return;
                }
                List<String> tools = FakeOpenAi.tools(FAKE.chat(0));
                if (tools.isEmpty()) {
                    R.fail("mcp_tool_provider", "The model was offered no tools. Give the builder a tool provider made from the client, as assistantWithAllTools does. (If yours has one: the filter dropped both names, because the server does not know them. Compare the spelling.)");
                    return;
                }
                if (!new java.util.TreeSet<>(tools).equals(new java.util.TreeSet<>(List.of("list_directory", "read_text_file")))) {
                    R.fail("mcp_tool_provider", (tools.size() > 2 ? "Setu was offered " + tools.size() + " tools" + (tools.stream().anyMatch(t -> t.matches("(write|edit|move|copy|create|append|delete).*")) ? ", including ones that write or change files" : "")
                            + ". Keep only the two it needs, by name, on the McpToolProvider builder."
                            : "These are not the two tools Setu needs to read notices. The filter keeps only names that the server knows, and drops every other name without an error: compare both names."),
                            "[list_directory, read_text_file]", tools.toString());
                    return;
                }
                if (FAKE.chatRequests.size() < 2 || !FAKE.chatRequests.get(1).contains("track-work.txt")) {
                    R.fail("mcp_tool_provider", "The model asked to list the folder, but the server's answer never came back to it.");
                    return;
                }
                if (FAKE.chatRequests.size() > 2) {
                    R.fail("mcp_tool_provider", "For one question the model was called " + FAKE.chatRequests.size() + " times. Two are enough here: one asks for the folder, one answers. Every call costs money, so ask the assistant once.", "2 calls", FAKE.chatRequests.size() + " calls");
                    return;
                }
                if (!"There is track work near Karjat on Sunday.".equals(got)) {
                    R.fail("mcp_tool_provider", "chat(...) should return the model's final answer.", "There is track work near Karjat on Sunday.", String.valueOf(got));
                    return;
                }
            }
            R.pass("mcp_tool_provider", "Two of the server's tools: enough to read notices, and nothing that can write, move or delete a file.");
        });
    }
}
