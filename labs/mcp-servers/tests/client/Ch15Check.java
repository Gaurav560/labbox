package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Properties;

import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.mcp.McpConnectionInfo;
import org.springframework.ai.mcp.McpToolFilter;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 10: the assistant, a Spring AI MCP client, with the real Opsdesk over stdio and a fake model. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch15Check {

    static final FakeOpenAi AI = new FakeOpenAi();
    static final Path WORK = Path.of("").toAbsolutePath();

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) throws Exception {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
        // The learner's own connection, with /workspace/10-client pointing at this copy of the project.
        var p = new Properties();
        try (var in = Files.newInputStream(WORK.resolve("src/main/resources/application.properties"))) {
            p.load(in);
        }
        String args = p.getProperty("spring.ai.mcp.client.stdio.connections.opsdesk.args", "");
        r.add("spring.ai.mcp.client.stdio.connections.opsdesk.args", () -> args.replace("/workspace/10-client", WORK.toString()));
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    List<ToolCallbackProvider> providers;

    @Autowired
    ApplicationContext context;

    @LocalServerPort
    int port;

    /** A tool that Opsdesk does not have (yet), with these annotations. */
    static McpSchema.Tool madeUp(String name, McpSchema.ToolAnnotations annotations) {
        return McpSchema.Tool.builder(name, java.util.Map.of("type", "object")).description("Made up by the check.")
                .annotations(annotations).build();
    }

    static McpSchema.ToolAnnotations readOnly(Boolean hint) {
        return McpSchema.ToolAnnotations.builder().title("Made up").readOnlyHint(hint).build();
    }

    /** What the learner's filter does with a tool: "kept", "left out", or the exception it ended with. */
    static String ask(McpToolFilter filter, McpSchema.Tool tool) {
        var opsdesk = McpConnectionInfo.builder().clientInfo(new McpSchema.Implementation("check", "1"))
                .clientCapabilities(McpSchema.ClientCapabilities.builder().build())
                .initializeResult(new McpSchema.InitializeResult("2025-11-25", McpSchema.ServerCapabilities.builder().build(),
                        new McpSchema.Implementation("opsdesk", "1.0.0"), null)).build();
        try {
            return filter.test(opsdesk, tool) ? "kept" : "left out";
        } catch (RuntimeException e) {
            return "stopped with a " + e.getClass().getSimpleName();
        }
    }

    List<String> toolNames() {
        return providers.stream().flatMap(p -> Arrays.stream(p.getToolCallbacks())).map(t -> t.getToolDefinition().name()).toList();
    }

    @Test
    void clientFilter() {
        R.task("client_filter", () -> {
            var names = toolNames();
            var mine = context.getBeansOfType(McpToolFilter.class);
            if (!names.contains("search_incidents") && mine.size() == 1 && ask(mine.values().iterator().next(), madeUp("oncall_rota", readOnly(true))).equals("left out")) {
                R.fail("client_filter", "your filter leaves out search_incidents, a tool that says it only reads" + (names.isEmpty() ? ", and every other one." : ", and keeps " + names
                        + ". It is the wrong way round.") + " It answers true for a tool that the model may be offered.", "search_incidents, ...", names.toString());
                return;
            }
            if (!names.contains("search_incidents")) {
                R.fail("client_filter", "the assistant has none of Opsdesk's tools: it could not start Opsdesk over stdio. Check the connection in "
                        + "application.properties, and build opsdesk (cd opsdesk && mvn -q -o package -DskipTests).", "search_incidents, ...", names.toString());
                return;
            }
            var writes = names.stream().filter(n -> n.contains("rollback_deploy") || n.contains("acknowledge_incident")).toList();
            var filters = context.getBeansOfType(McpToolFilter.class);
            if (!writes.isEmpty() && filters.size() > 1) {
                R.fail("client_filter", "you have " + filters.size() + " McpToolFilter beans (" + String.join(", ", filters.keySet()) + "). Spring AI uses a filter "
                        + "only when it is the only one; with two it uses none, and every tool gets through. Put the whole rule into one bean.",
                        "one McpToolFilter bean", names.toString());
                return;
            }
            if (!writes.isEmpty()) {
                R.fail("client_filter", "the assistant can still change production: " + writes + (filters.isEmpty()
                        ? ". There is no McpToolFilter bean yet: add one in ReadOnlyTools (a @Bean method) that keeps only the tools whose label says read-only."
                        : ". Your filter keeps them: look at what it does with a tool whose readOnlyHint is false."), "read-only tools only", names.toString());
                return;
            }
            if (filters.isEmpty()) {
                R.fail("client_filter", "the two writing tools are gone, but there is no McpToolFilter bean. Decide with a filter, in ReadOnlyTools, not in Opsdesk "
                        + "or later in the assistant.", "one McpToolFilter bean", "none");
                return;
            }
            // Next month Opsdesk may have tools that nobody has heard of today. What does the rule say about them?
            var filter = filters.values().iterator().next();
            String newWrite = ask(filter, madeUp("restart_service", readOnly(false)));
            if (!newWrite.equals("left out")) {
                R.fail("client_filter", "today's two writing tools are out. But the check showed your filter a tool that Opsdesk may get next month, restart_service, labelled "
                        + "readOnlyHint false, and it was not left out. A list of names cannot know new tools: decide by the label.", "left out", newWrite);
                return;
            }
            String newRead = ask(filter, madeUp("oncall_rota", readOnly(true)));
            if (!newRead.equals("kept")) {
                R.fail("client_filter", "the check showed your filter a new tool, oncall_rota, labelled readOnlyHint true. The assistant may use it, but it was not kept. "
                        + "Decide by the label, not by the name.", "kept", newRead);
                return;
            }
            String noAnnotations = ask(filter, madeUp("mystery_tool", null));
            if (!noAnnotations.equals("left out")) {
                R.fail("client_filter", "the check showed your filter a tool with no annotations at all: annotations() is null. Unknown means no: leave it out.",
                        "left out", noAnnotations);
                return;
            }
            String noHint = ask(filter, madeUp("silent_tool", readOnly(null)));
            if (!noHint.equals("left out")) {
                R.fail("client_filter", "the check showed your filter a tool whose annotations do not say whether it only reads: readOnlyHint() is null. "
                        + "Unknown means no: leave it out.", "left out", noHint);
                return;
            }
            R.pass("client_filter", "The assistant started Opsdesk over stdio and kept " + names.size() + " read-only tools; rollback_deploy and "
                    + "acknowledge_incident never reach the model, and neither would a new writing tool or one that says nothing about itself.");
        });
    }

    @Test
    void assistantAnswer() {
        R.task("assistant_answer", () -> {
            AI.reset();
            AI.script = body -> body.contains("\"role\":\"tool\"")
                    ? FakeOpenAi.Reply.text("CHECK-ANSWER: checkout has two open incidents.")
                    : FakeOpenAi.Reply.tool("search_incidents", "{\"service\":\"CHECKOUT\"}");
            var http = java.net.http.HttpClient.newHttpClient();
            var resp = http.send(java.net.http.HttpRequest.newBuilder(java.net.URI.create(
                            "http://127.0.0.1:" + port + "/ask?q=" + java.net.URLEncoder.encode("Is checkout broken?", "UTF-8"))).build(),
                    java.net.http.HttpResponse.BodyHandlers.ofString());
            if (AI.chatRequests.isEmpty()) {
                R.fail("assistant_answer", "/ask never reached the model.", "a model request", "HTTP " + resp.statusCode() + ": " + resp.body());
                return;
            }
            var first = AI.chat(0);
            var offered = FakeOpenAi.tools(first);
            if (!offered.contains("search_incidents")) {
                R.fail("assistant_answer", "the model was offered no Opsdesk tools, so it can only guess. Give the ChatClient the ToolCallbackProvider "
                        + "that the MCP client starter made (ask for it in the constructor).", "tools offered: search_incidents, ...", offered.toString());
                return;
            }
            String system = String.join(" ", FakeOpenAi.texts(first, "system"));
            if (!system.contains("never guess")) {
                R.fail("assistant_answer", "the model got the tools, but not its rules. Send Assistant.SYSTEM as the system message with every question.",
                        "the SYSTEM text", system.isEmpty() ? "(no system message)" : system);
                return;
            }
            String asked = String.join(" ", FakeOpenAi.texts(first, "user"));
            if (!asked.contains("Is checkout broken?")) {
                R.fail("assistant_answer", "the engineer asked \"Is checkout broken?\", and the model never saw that question. Send it as the user message.", "Is checkout broken?",
                        asked.isEmpty() ? "(no user message)" : asked);
                return;
            }
            String toolResult = AI.chatRequests.size() > 1 ? String.join(" ", FakeOpenAi.texts(AI.chat(1), "tool")) : "";
            if (!toolResult.contains("INC-2041")) {
                R.fail("assistant_answer", "the model asked for search_incidents, but Opsdesk's answer never came back to it.", "INC-2041 ...", toolResult);
                return;
            }
            if (resp.statusCode() != 200 || !resp.body().contains("CHECK-ANSWER")) {
                R.fail("assistant_answer", "/ask should return the model's final answer.", "CHECK-ANSWER: ...", "HTTP " + resp.statusCode() + ": " + resp.body());
                return;
            }
            if (!resp.body().strip().equals("CHECK-ANSWER: checkout has two open incidents.")) {
                R.fail("assistant_answer", "/ask should return the model's final words and nothing around them: content() gives exactly these.",
                        "CHECK-ANSWER: checkout has two open incidents.", resp.body());
                return;
            }
            R.pass("assistant_answer", "The model was offered " + offered.size() + " of Opsdesk's tools, asked for search_incidents, Spring AI ran it on Opsdesk over "
                    + "stdio (INC-2041 came back), and /ask returned the final answer.");
        });
    }
}
