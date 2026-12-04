package com.opsdesk.check;

import java.io.File;
import java.net.Socket;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Properties;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/**
 * Chapter 14: the whole team. The learner's own Opsdesk (opsdesk/, built by prepare.sh) runs as a separate process on
 * port 8080, with the API key from the environment; the assistant connects to it as configured, with a fake model.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WholeTeamCheck {

    static final FakeOpenAi AI = new FakeOpenAi();
    static final Path WORK = Path.of("").toAbsolutePath();
    static Process opsdesk;

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) throws Exception {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
        startOpsdesk();
        // If the assistant still starts Opsdesk itself (the starter), point that at this copy of the project.
        var p = props();
        String args = p.getProperty("spring.ai.mcp.client.stdio.connections.opsdesk.args");
        if (args != null) {
            r.add("spring.ai.mcp.client.stdio.connections.opsdesk.args", () -> args.replace("/workspace/14-whole-team", WORK.toString()));
        }
    }

    static Properties props() throws Exception {
        var p = new Properties();
        try (var in = Files.newInputStream(WORK.resolve("src/main/resources/application.properties"))) {
            p.load(in);
        }
        return p;
    }

    /** Opsdesk as the platform team runs it: its own process on 8080, the key and the state secret from the environment. */
    static void startOpsdesk() throws Exception {
        File jar = WORK.resolve("opsdesk/target/opsdesk-1.0.0.jar").toFile();
        if (!jar.exists()) {
            return;
        }
        opsdesk = new ProcessBuilder("java", "-Xmx256m", "-jar", jar.getPath(), "--server.port=8080", "--spring.main.banner-mode=off")
                .directory(WORK.resolve("opsdesk").toFile())
                .redirectErrorStream(true)
                .redirectOutput(new File("/tmp/check/whole-team-opsdesk.log"))
                .start();
        Runtime.getRuntime().addShutdownHook(new Thread(() -> opsdesk.destroyForcibly()));
        long end = System.currentTimeMillis() + 90_000;
        while (System.currentTimeMillis() < end && opsdesk.isAlive()) {
            try (var s = new Socket("127.0.0.1", 8080)) {
                return;
            } catch (Exception notYet) {
                Thread.sleep(300);
            }
        }
    }

    @AfterAll
    static void stop() {
        AI.stop();
        if (opsdesk != null) opsdesk.destroyForcibly();
    }

    @Autowired
    List<ToolCallbackProvider> providers;

    @LocalServerPort
    int port;

    List<ToolCallback> tools() {
        return providers.stream().flatMap(p -> Arrays.stream(p.getToolCallbacks())).toList();
    }

    List<String> names() {
        return tools().stream().map(t -> t.getToolDefinition().name()).toList();
    }

    HttpResponse<String> ask(String q) throws Exception {
        return HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI.create(
                "http://127.0.0.1:" + port + "/ask?q=" + URLEncoder.encode(q, StandardCharsets.UTF_8))).build(), HttpResponse.BodyHandlers.ofString());
    }

    static String lastLine(String body) {
        var lines = body.strip().lines().toList();
        return lines.isEmpty() ? "" : lines.get(lines.size() - 1).strip();
    }

    @Test
    void secureClient() {
        R.task("secure_client", () -> {
            var p = props();
            if (p.getProperty("spring.ai.mcp.client.stdio.connections.opsdesk.command") != null) {
                R.fail("secure_client", "the assistant still starts its own Opsdesk over stdio. Opsdesk is one shared service on port 8080 now: "
                        + "replace the stdio lines with spring.ai.mcp.client.streamable-http.connections.opsdesk.url=http://localhost:8080 and "
                        + "protocol=MODERN.");
                return;
            }
            String url = p.getProperty("spring.ai.mcp.client.streamable-http.connections.opsdesk.url", "");
            if (!url.contains(":8080")) {
                R.fail("secure_client", "connect to Opsdesk over HTTP: spring.ai.mcp.client.streamable-http.connections.opsdesk.url=http://localhost:8080.",
                        "http://localhost:8080", url.isEmpty() ? "(not set)" : url);
                return;
            }
            String code = Files.readString(WORK.resolve("src/main/resources/application.properties"))
                    + Files.readString(WORK.resolve("src/main/java/com/kaveri/assistant/OpsdeskKey.java"));
            if (code.contains("lab-only-opsdesk-api-key")) {
                R.fail("secure_client", "the API key is written in the code. Take it from the environment: @Value(\"${OPSDESK_API_KEY}\").");
                return;
            }
            var names = names();
            var search = tools().stream().filter(t -> t.getToolDefinition().name().endsWith("search_incidents")).findFirst();
            if (search.isEmpty()) {
                R.fail("secure_client", "the assistant has none of Opsdesk's tools.", "opsdesk_search_incidents, ...", names.toString());
                return;
            }
            var writes = names.stream().filter(n -> n.contains("acknowledge_incident") || n.contains("rollback_deploy")).toList();
            if (!writes.isEmpty()) {
                R.fail("secure_client", "the assistant can still change production: " + writes + ". Keep only tools whose annotations say "
                        + "readOnlyHint true, with an McpModernToolFilter bean.", "read-only tools only", names.toString());
                return;
            }
            String found = search.get().call("{\"service\":\"CHECKOUT\"}");
            if (!found.contains("INC-2041")) {
                R.fail("secure_client", "a call to search_incidents through the assistant's connection did not come back with checkout's incidents.",
                        "INC-2041 ...", found);
                return;
            }
            R.pass("secure_client", "The assistant reached the shared Opsdesk on 8080 over the 2026 protocol, with the key from the environment, "
                    + "and kept " + names.size() + " read-only tools; search_incidents answered through it (INC-2041).");
        });
    }

    @Test
    void citeSources() {
        R.task("cite_sources", () -> {
            AI.reset();
            // Three tool calls (search, get_incident, search again), then the answer; or no tool at all for a plain question.
            AI.script = body -> {
                if (body.contains("CHECK-NO-TOOLS")) return FakeOpenAi.Reply.text("CHECK-PLAIN: hello.");
                int done = body.split("\"role\":\"tool\"", -1).length - 1;
                return switch (done) {
                    case 0 -> FakeOpenAi.Reply.tool("opsdesk_search_incidents", "{\"service\":\"CHECKOUT\"}");
                    case 1 -> FakeOpenAi.Reply.tool("opsdesk_get_incident", "{\"id\":\"INC-2041\"}");
                    case 2 -> FakeOpenAi.Reply.tool("opsdesk_search_incidents", "{\"service\":\"PAYMENTS_API\"}");
                    default -> FakeOpenAi.Reply.text("CHECK-ANSWER: checkout has two open incidents.");
                };
            };
            var resp = ask("Is checkout broken?");
            if (resp.statusCode() != 200 || !resp.body().contains("CHECK-ANSWER")) {
                R.fail("cite_sources", "/ask should return the model's answer.", "CHECK-ANSWER: ...", "HTTP " + resp.statusCode() + ": " + resp.body());
                return;
            }
            String last = lastLine(resp.body());
            String want = "Sources: search_incidents, get_incident";
            if (!last.equals(want)) {
                R.fail("cite_sources", "the model used search_incidents, get_incident, then search_incidents again. The answer's last line should "
                        + "name each tool once, in the order used, without the opsdesk_ prefix.", want, last);
                return;
            }
            var plain = ask("CHECK-NO-TOOLS: say hello");
            String plainLast = lastLine(plain.body());
            if (!plainLast.equals("Sources: none")) {
                R.fail("cite_sources", "when no tool ran, say so: the last line should be \"Sources: none\", so an engineer knows the answer rests "
                        + "on nothing from Opsdesk. (Each question starts with an empty set.)", "Sources: none", plainLast);
                return;
            }
            R.pass("cite_sources", "Three tool calls gave \"" + want + "\", and a question with no tool call gave \"Sources: none\".");
        });
    }
}
