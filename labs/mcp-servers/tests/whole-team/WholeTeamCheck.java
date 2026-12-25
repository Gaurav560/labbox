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
import java.util.Map;
import java.util.Properties;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import io.modelcontextprotocol.modern.McpSchema;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.mcp.modern.client.McpModernConnectionInfo;
import org.springframework.ai.mcp.modern.client.McpModernToolFilter;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ApplicationContext;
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
        // A connection of the older kind would shake hands at the start and end it with a puzzling error. Without the handshake
        // the assistant starts, and the check can say what is missing. (It means nothing to a MODERN connection.)
        r.add("spring.ai.mcp.client.initialized", () -> "false");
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

    @Autowired
    ApplicationContext context;

    @LocalServerPort
    int port;

    List<ToolCallback> tools() {
        return providers.stream().flatMap(p -> Arrays.stream(p.getToolCallbacks())).toList();
    }

    List<String> names() {
        return tools().stream().map(t -> t.getToolDefinition().name()).toList();
    }

    HttpRequest question(String q) {
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/ask?q=" + URLEncoder.encode(q, StandardCharsets.UTF_8))).build();
    }

    HttpResponse<String> ask(String q) throws Exception {
        return HttpClient.newHttpClient().send(question(q), HttpResponse.BodyHandlers.ofString());
    }

    /** Why the assistant has no tools from the shared Opsdesk, in one sentence, or null when it has them. */
    String connectionProblem() throws Exception {
        var p = props();
        if (p.getProperty("spring.ai.mcp.client.stdio.connections.opsdesk.command") != null) {
            return "the assistant still starts its own Opsdesk over stdio. Opsdesk is one shared service on port 8080 now: replace the stdio lines in "
                    + "application.properties with a streamable-http connection named opsdesk.";
        }
        String url = p.getProperty("spring.ai.mcp.client.streamable-http.connections.opsdesk.url", "");
        if (!url.contains(":8080")) {
            return "application.properties has no streamable-http connection named opsdesk to port 8080. Its url is "
                    + (url.isEmpty() ? "not set." : url + ".");
        }
        if (url.replaceAll("/+$", "").endsWith("/mcp")) {
            return "the url of the connection ends in /mcp, and the client adds /mcp by itself, so it asks for /mcp/mcp. Give only the server: http://localhost:8080.";
        }
        String protocol = p.getProperty("spring.ai.mcp.client.streamable-http.connections.opsdesk.protocol", "").strip();
        if (!protocol.equalsIgnoreCase("MODERN")) {
            return "the connection is there, but it speaks the older protocol, with a handshake that Opsdesk has refused since chapter 12. Its setting protocol is "
                    + (protocol.isEmpty() ? "missing" : protocol) + ": it has to be MODERN.";
        }
        try {
            if (names().stream().anyMatch(n -> n.endsWith("search_incidents"))) return null;
            return "the assistant has none of Opsdesk's tools: " + (names().isEmpty() ? "its list is empty." : "it has only " + names() + ".");
        } catch (RuntimeException e) {
            String why = String.valueOf(e.getMessage()) + (e.getCause() == null ? "" : " " + e.getCause().getMessage());
            if (why.contains("401")) {
                return context.getBeansOfType(io.modelcontextprotocol.modern.client.transport.McpHttpRequestCustomizer.class).isEmpty()
                        ? "Opsdesk answered 401: the assistant sends no key. Add the bean apiKeyHeader in OpsdeskKey.java (a method with @Bean)."
                        : "Opsdesk answered 401: your bean runs, but the key does not arrive as the door wants it. The header is Authorization, and its value is "
                                + "the word Bearer, one space, and the key from the variable OPSDESK_API_KEY.";
            }
            return "the assistant could not get the tools of the shared Opsdesk: " + why.lines().findFirst().orElse("");
        }
    }

    /** A tool that Opsdesk does not have (yet), with these annotations. */
    static McpSchema.Tool madeUp(String name, McpSchema.ToolAnnotations annotations) {
        return McpSchema.Tool.builder(name, Map.of("type", "object")).description("Made up by the check.").annotations(annotations).build();
    }

    static McpSchema.ToolAnnotations readOnly(Boolean hint) {
        return McpSchema.ToolAnnotations.builder().title("Made up").readOnlyHint(hint).build();
    }

    /** What the learner's filter does with a tool: "kept", "left out", or the exception it ended with. */
    static String filtered(McpModernToolFilter filter, McpSchema.Tool tool) {
        try {
            return filter.test(new McpModernConnectionInfo("opsdesk", McpSchema.Implementation.builder("check", "1").build()), tool) ? "kept" : "left out";
        } catch (RuntimeException e) {
            return "stopped with a " + e.getClass().getSimpleName();
        }
    }

    static String lastLine(String body) {
        var lines = body.strip().lines().toList();
        return lines.isEmpty() ? "" : lines.get(lines.size() - 1).strip();
    }

    @Test
    void secureClient() {
        R.task("secure_client", () -> {
            String keyFile = keyInAFile();
            if (keyFile != null) {
                R.fail("secure_client", "the API key is written in " + keyFile + ", and from there it goes into Git for everybody to read. Take it from the "
                        + "environment variable OPSDESK_API_KEY.");
                return;
            }
            String problem = connectionProblem();
            if (problem != null) {
                R.fail("secure_client", problem);
                return;
            }
            var names = names();
            var search = tools().stream().filter(t -> t.getToolDefinition().name().endsWith("search_incidents")).findFirst();
            var writes = names.stream().filter(n -> n.contains("acknowledge_incident") || n.contains("rollback_deploy")).toList();
            var filters = context.getBeansOfType(McpModernToolFilter.class);
            if (!writes.isEmpty()) {
                R.fail("secure_client", "the assistant can change production: " + writes + (filters.isEmpty()
                        ? ". There is no McpModernToolFilter bean: keep the rule of chapter 10 in ReadOnlyTools, in the filter type for the new connection."
                        : ". Your filter lets such a tool through: look at what it says about a tool whose readOnlyHint is false."), "read-only tools only", names.toString());
                return;
            }
            // The rule of chapter 10 must still be a rule about the label, also for tools that nobody has heard of today.
            var filter = filters.isEmpty() ? null : filters.values().iterator().next();
            if (filter != null) {
                String newWrite = filtered(filter, madeUp("restart_service", readOnly(false)));
                String newRead = filtered(filter, madeUp("oncall_rota", readOnly(true)));
                String noAnnotations = filtered(filter, madeUp("mystery_tool", null));
                String noHint = filtered(filter, madeUp("silent_tool", readOnly(null)));
                if (!newWrite.equals("left out") || !newRead.equals("kept")) {
                    R.fail("secure_client", "today's writing tool, acknowledge_incident, is out. But the check showed your filter two tools that Opsdesk may get next month: restart_service "
                            + "(readOnlyHint false) and oncall_rota (readOnlyHint true). Decide by the label, not by the name.",
                            "restart_service left out, oncall_rota kept", "restart_service " + newWrite + ", oncall_rota " + newRead);
                    return;
                }
                if (!noAnnotations.equals("left out") || !noHint.equals("left out")) {
                    R.fail("secure_client", "the check showed your filter a tool with no annotations and one whose annotations do not say whether it only reads. "
                            + "Unknown means no: leave both out, as in chapter 10.", "both left out", "no annotations: " + noAnnotations + "; no readOnlyHint: " + noHint);
                    return;
                }
            }
            String found = search.orElseThrow().call("{\"service\":\"CHECKOUT\"}");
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
            String problem = connectionProblem();
            if (problem != null) {
                R.fail("cite_sources", "this task needs the tools of the shared Opsdesk, so finish the first one: " + problem);
                return;
            }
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
            String toModel = AI.chatRequests.size() > 1 ? String.join(" ", FakeOpenAi.texts(AI.chat(1), "tool")) : "";
            if (!toModel.contains("INC-2041")) {
                R.fail("cite_sources", "the model called search_incidents, and Opsdesk's answer never came back to it. The wrapper notes the name and then runs the real tool: it returns "
                        + "what tool.call(input, context) gives.", "INC-2041 ...", toModel.isBlank() ? "(nothing)" : toModel);
                return;
            }
            if (last.equals("Sources: none")) {
                R.fail("cite_sources", "the model used three tools, and the last line says none. Either Recorded.call leaves no note in used, or the model got the "
                        + "real tools and not the wrapped ones.", want, last);
                return;
            }
            if (!last.equals(want)) {
                R.fail("cite_sources", "the model used search_incidents, get_incident, then search_incidents again. The answer's last line should "
                        + "name each tool once, in the order used, without the opsdesk_ prefix.", want, last);
                return;
            }
            var written = resp.body().strip().lines().toList();
            if (written.size() < 3 || !written.get(written.size() - 2).isBlank()) {
                R.fail("cite_sources", "the last line is right. Between the model's words and that line belongs a blank line, so that nobody takes it for a part of the answer.",
                        "the answer, a blank line, the sources", resp.body().strip());
                return;
            }
            // An error is an answer of Opsdesk too: the tool ran, so it is a source.
            AI.script = b -> b.contains("\"role\":\"tool\"") ? FakeOpenAi.Reply.text("CHECK-UNKNOWN: there is no such incident.")
                    : FakeOpenAi.Reply.tool("opsdesk_get_incident", "{\"id\":\"INC-1234\"}");
            String unknownLast = lastLine(ask("What about INC-1234?").body());
            if (!unknownLast.equals("Sources: get_incident")) {
                R.fail("cite_sources", "the model asked get_incident for INC-1234, and Opsdesk answered with an error: there is no such incident. That is a fact from Opsdesk too, and the last line "
                        + "leaves it out. An error ends tool.call with an exception, so note the name before the tool runs.", "Sources: get_incident", unknownLast);
                return;
            }
            AI.script = b -> FakeOpenAi.Reply.text("CHECK-PLAIN: hello.");
            var plain = ask("CHECK-NO-TOOLS: say hello");
            String plainLast = lastLine(plain.body());
            if (!plainLast.equals("Sources: none")) {
                R.fail("cite_sources", "when no tool ran, say so: the last line should be \"Sources: none\", so an engineer knows the answer rests "
                        + "on nothing from Opsdesk. (Each question starts with an empty set.)", "Sources: none", plainLast);
                return;
            }
            // Two questions at once: the first one waits for the model's last word while the second one runs from start to end.
            var firstWaits = new CountDownLatch(1);
            var secondDone = new CountDownLatch(1);
            AI.script = body -> {
                boolean first = body.contains("CHECK-FIRST"), toolRan = body.contains("\"role\":\"tool\"");
                if (!toolRan) {
                    return first ? FakeOpenAi.Reply.tool("opsdesk_search_incidents", "{\"service\":\"CHECKOUT\"}")
                            : FakeOpenAi.Reply.tool("opsdesk_get_incident", "{\"id\":\"INC-2041\"}");
                }
                if (first) {
                    firstWaits.countDown();
                    try {
                        secondDone.await(20, TimeUnit.SECONDS);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
                return FakeOpenAi.Reply.text("CHECK-ANSWER");
            };
            CompletableFuture<HttpResponse<String>> one = HttpClient.newHttpClient().sendAsync(question("CHECK-FIRST: is checkout broken?"),
                    HttpResponse.BodyHandlers.ofString());
            firstWaits.await(20, TimeUnit.SECONDS);
            String two = lastLine(ask("CHECK-SECOND: who owns INC-2041?").body());
            secondDone.countDown();
            String oneLast = lastLine(one.get(30, TimeUnit.SECONDS).body());
            if (!oneLast.equals("Sources: search_incidents") || !two.equals("Sources: get_incident")) {
                R.fail("cite_sources", "two engineers asked at the same time, and their sources got mixed. One question used search_incidents, the other get_incident. "
                        + "Make a new set for each question, inside ask, and keep it out of the fields of the class.",
                        "Sources: search_incidents | Sources: get_incident", oneLast + " | " + two);
                return;
            }
            R.pass("cite_sources", "Three tool calls gave \"" + want + "\", a question with no tool call gave \"Sources: none\", and two questions at the same time "
                    + "kept their sources apart.");
        });
    }

    /** The file under src/main in which the API key itself is written, or null. */
    static String keyInAFile() throws Exception {
        String key = System.getenv().getOrDefault("OPSDESK_API_KEY", "no key in the check");
        try (var files = Files.walk(WORK.resolve("src/main"))) {
            for (Path f : files.filter(Files::isRegularFile).toList()) {
                String text = Files.readString(f, StandardCharsets.ISO_8859_1);
                if (text.contains("lab-only-opsdesk-api-key") || text.contains(key)) return f.getFileName().toString();
            }
        }
        return null;
    }
}
