package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Properties;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 15: the assistant, a Spring AI MCP client, with the real Opsdesk over stdio and a fake model. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch15Check {

    static final FakeOpenAi AI = new FakeOpenAi();
    static final Path WORK = Path.of("").toAbsolutePath();

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) throws Exception {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
        // The learner's own connection, with /workspace/15-client pointing at this copy of the project.
        var p = new Properties();
        try (var in = Files.newInputStream(WORK.resolve("src/main/resources/application.properties"))) {
            p.load(in);
        }
        String args = p.getProperty("spring.ai.mcp.client.stdio.connections.opsdesk.args", "");
        r.add("spring.ai.mcp.client.stdio.connections.opsdesk.args", () -> args.replace("/workspace/15-client", WORK.toString()));
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    List<ToolCallbackProvider> providers;

    @LocalServerPort
    int port;

    List<String> toolNames() {
        return providers.stream().flatMap(p -> Arrays.stream(p.getToolCallbacks())).map(t -> t.getToolDefinition().name()).toList();
    }

    @Test
    void clientFilter() {
        R.task("client_filter", () -> {
            var names = toolNames();
            if (!names.contains("search_incidents")) {
                R.fail("client_filter", "the assistant has none of Opsdesk's tools: it could not start Opsdesk over stdio. Check the connection in "
                        + "application.properties, and build opsdesk (cd opsdesk && mvn -q -o package -DskipTests).", "search_incidents, ...", names.toString());
                return;
            }
            var writes = names.stream().filter(n -> n.contains("rollback_deploy") || n.contains("acknowledge_incident")).toList();
            if (!writes.isEmpty()) {
                R.fail("client_filter", "the assistant can still change production: " + writes + ". Add an McpToolFilter bean that keeps only tools "
                        + "whose annotations have readOnlyHint true.", "read-only tools only", names.toString());
                return;
            }
            R.pass("client_filter", "The assistant started Opsdesk over stdio and kept " + names.size() + " read-only tools; rollback_deploy and "
                    + "acknowledge_incident never reach the model.");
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
                R.fail("assistant_answer", "the model was offered no Opsdesk tools, so it can only guess. Pass the ToolCallbackProvider to "
                        + "defaultToolCallbacks on the ChatClient builder.", "tools offered: search_incidents, ...", offered.toString());
                return;
            }
            String system = String.join(" ", FakeOpenAi.texts(first, "system"));
            if (!system.contains("never guess")) {
                R.fail("assistant_answer", "send Assistant.SYSTEM as the system message (defaultSystem): it tells the model to use the tools for every fact.",
                        "the SYSTEM text", system.isEmpty() ? "(no system message)" : system);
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
            R.pass("assistant_answer", "The model was offered Opsdesk's read-only tools, asked for search_incidents, Spring AI ran it on Opsdesk over "
                    + "stdio (INC-2041 came back), and /ask returned the final answer.");
        });
    }
}
