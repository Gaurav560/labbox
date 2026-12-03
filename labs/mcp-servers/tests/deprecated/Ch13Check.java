package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 13: no sampling, no roots; the server brings its own model and its own settings. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch13Check {

    static final FakeOpenAi AI = new FakeOpenAi();
    static final Path TOP;
    static final Path RUNBOOKS;

    static {
        try {
            TOP = Files.createTempDirectory("ch13");
            RUNBOOKS = Files.createDirectory(TOP.resolve("runbooks"));
            Files.writeString(RUNBOOKS.resolve("payments-api-settlement.md"), "# payments-api: settlement batch stuck\nCHECK-RUNBOOK-TEXT\n");
            Files.writeString(RUNBOOKS.resolve("checkout-gateway-timeouts.md"), "# checkout: card gateway timeouts\n");
            Files.writeString(TOP.resolve("secret.txt"), "TOP-SECRET-PAYOUT-KEY\n");
            Files.createSymbolicLink(RUNBOOKS.resolve("shortcut.md"), TOP.resolve("secret.txt"));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
        r.add("opsdesk.runbook-dir", RUNBOOKS::toString);
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @LocalServerPort
    int port;

    /** A plain client: no sampling, no roots, like most real clients. */
    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(15)).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        return r.content().stream().filter(x -> x instanceof McpSchema.TextContent)
                .map(x -> ((McpSchema.TextContent) x).text()).reduce("", (a, b) -> a + b);
    }

    static McpSchema.CallToolResult call(McpSyncClient c, String tool, Map<String, Object> args) {
        return c.callTool(new McpSchema.CallToolRequest(tool, args));
    }

    @Test
    void summariseLogs() {
        R.task("summarise_logs", () -> {
            AI.reset();
            AI.script = body -> FakeOpenAi.Reply.text("CHECK-SUMMARY: card payments time out for some checkout shops.");
            try (McpSyncClient c = client()) {
                var r = call(c, "summarise_incident", Map.of("id", "INC-2041"));
                if (AI.chatRequests.isEmpty()) {
                    R.fail("summarise_logs", "a client without sampling got no summary: Opsdesk never called its own model. "
                            + "Use chat.prompt().system(SYSTEM).user(brief(...)).call().content().", "a request to the model", text(r));
                    return;
                }
                var req = AI.chat(-1);
                String system = String.join(" ", FakeOpenAi.texts(req, "system"));
                String user = String.join(" ", FakeOpenAi.texts(req, "user"));
                if (!system.contains("Use only the timeline")) {
                    R.fail("summarise_logs", "send SummaryTools.SYSTEM as the system message: it tells the model to use only the timeline and never invent facts.",
                            "the SYSTEM text", system.isEmpty() ? "(no system message)" : system);
                    return;
                }
                if (!user.contains("INC-2041") || !user.contains("v413")) {
                    R.fail("summarise_logs", "the user message should be brief(incident): the incident and its timeline, so the model has facts to summarise.",
                            "INC-2041 ... v413 ...", user.length() > 160 ? user.substring(0, 160) + "..." : user);
                    return;
                }
                if (Boolean.TRUE.equals(r.isError()) || !text(r).contains("CHECK-SUMMARY")) {
                    R.fail("summarise_logs", "return the model's text as the result.", "CHECK-SUMMARY: ...", text(r));
                    return;
                }
                AI.failStatus = 503;
                var down = call(c, "summarise_incident", Map.of("id", "INC-2041"));
                String t = text(down);
                if (!t.contains("09:47") || t.contains("Exception") || t.contains("503")) {
                    R.fail("summarise_logs", "when the model is down, catch the exception, log it, and answer with the incident's key events instead "
                            + "(Entry.key()): the engineer still gets the facts, and no stack trace.", "the key events, like 09:47 Suspected cause ...",
                            t.length() > 200 ? t.substring(0, 200) + "..." : t);
                    return;
                }
                R.pass("summarise_logs", "summarise_incident works from a client with no sampling: Opsdesk sent its own system prompt and INC-2041's "
                        + "timeline to its model, and when the model was down it answered with the key events.");
            } finally {
                AI.reset();
            }
        });
    }

    @Test
    void noRoots() {
        R.task("no_roots", () -> {
            try (McpSyncClient c = client()) {
                var ok = call(c, "runbook_file", Map.of("name", "payments-api-settlement.md"));
                if (Boolean.TRUE.equals(ok.isError()) || !text(ok).contains("CHECK-RUNBOOK-TEXT")) {
                    R.fail("no_roots", "a client with no roots asked for payments-api-settlement.md and did not get it. Read the folder from the setting "
                            + "opsdesk.runbook-dir (@Value) instead of ctx.roots().", "the file's text", text(ok));
                    return;
                }
                String secret = TOP.resolve("secret.txt").toString();
                for (String bad : new String[]{"../secret.txt", secret, "shortcut.md"}) {
                    var r = call(c, "runbook_file", Map.of("name", bad));
                    if (text(r).contains("TOP-SECRET") || !Boolean.TRUE.equals(r.isError())) {
                        String why = bad.startsWith("..") ? "\"..\" climbed out of the runbook folder"
                                : bad.startsWith("/") ? "an absolute path replaced the folder (Path.resolve does that)"
                                : "a symbolic link inside the folder points outside it (compare toRealPath() with the folder's real path)";
                        R.fail("no_roots", "the name " + bad + " read a file outside the runbook folder: " + why + ". Refuse it with Results.error.",
                                "isError true, no secret", text(r));
                        return;
                    }
                }
                var miss = call(c, "runbook_file", Map.of("name", "storefront.md"));
                if (!Boolean.TRUE.equals(miss.isError()) || !text(miss).contains("payments-api-settlement.md") || !text(miss).contains("checkout-gateway-timeouts.md")) {
                    R.fail("no_roots", "for a file that does not exist, list the files that do, so the model can pick the right one.",
                            "a list with checkout-gateway-timeouts.md and payments-api-settlement.md", text(miss));
                    return;
                }
                R.pass("no_roots", "runbook_file reads from the configured folder for any client, and refuses \"..\", an absolute path and a "
                        + "symbolic link that leads outside it; a miss lists the real files.");
            }
        });
    }
}
