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
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 8: no sampling, no roots; the server brings its own model and its own settings. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ExtendWith(OutputCaptureExtension.class)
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
            // A neighbour whose name starts with the same letters: inside by its text, outside by its path.
            Files.writeString(Files.createDirectory(TOP.resolve("runbooks-private")).resolve("salaries.md"), "TOP-SECRET-SALARIES\n");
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
    void summariseLogs(CapturedOutput log) {
        R.task("summarise_logs", () -> {
            AI.reset();
            AI.script = body -> FakeOpenAi.Reply.text("CHECK-SUMMARY: card payments time out for some checkout shops.");
            try (McpSyncClient c = client()) {
                var r = call(c, "summarise_incident", Map.of("id", "INC-2041"));
                if (AI.chatRequests.isEmpty()) {
                    R.fail("summarise_logs", "a client without sampling got no summary: Opsdesk never called its own model. "
                            + "Ask the model with chat, the ChatClient this class already has: SYSTEM holds the rules, brief(...) the facts.",
                            "a request to the model", text(r));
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
                String note = text(r).replace("CHECK-SUMMARY: card payments time out for some checkout shops.", "").trim();
                if (!note.contains("incident_timeline") || !note.matches("(?is).*(model|\\bAI\\b|LLM).*")) {
                    R.fail("summarise_logs", "the summary is there, but nothing tells the reader that a language model wrote it, or where the facts are. "
                            + "After the model's text, add a short note that says so and names the tool incident_timeline.",
                            "the summary, then a note like: written by a language model, details with incident_timeline", text(r));
                    return;
                }
                if (AI.chatRequests.size() > 1) {
                    R.fail("summarise_logs", "one summary cost " + AI.chatRequests.size() + " requests to the model, and each one is paid for. content() asks the model every time it is called: call it once "
                            + "and keep its text in a variable.", "1 request", AI.chatRequests.size() + " requests");
                    return;
                }
                int asked = AI.chatRequests.size();
                var unknown = call(c, "summarise_incident", Map.of("id", "INC-9999"));
                if (!Boolean.TRUE.equals(unknown.isError()) || !text(unknown).contains("INC-9999") || AI.chatRequests.size() > asked) {
                    R.fail("summarise_logs", "INC-9999 does not exist. Keep the answer that the method had for that: an error with the id in it, before the model is asked.",
                            "isError true, no request to the model", "isError " + unknown.isError() + (AI.chatRequests.size() > asked ? ", the model was asked" : "") + ": " + text(unknown));
                    return;
                }
                AI.failStatus = 503;
                int before = log.getAll().length();
                var down = call(c, "summarise_incident", Map.of("id", "INC-2041"));
                String t = text(down);
                String shown = t.length() > 200 ? t.substring(0, 200) + "..." : t;
                if (!t.contains("09:47")) {
                    R.fail("summarise_logs", "the model was switched off, and the engineer got nothing useful. Catch the failure of the model call, write it to the log, "
                            + "and answer with the incident's key events (the entries whose key() is true).", "the key events, like 09:47 Suspected cause ...", shown);
                    return;
                }
                if (t.contains("Exception") || t.contains("503") || t.contains("the fake model is down")) {
                    R.fail("summarise_logs", "with the model switched off, the key events came, but with the technical error in the text. That belongs in the log; "
                            + "the engineer only needs to know that the summary model did not answer.", "the key events, no error text", shown);
                    return;
                }
                if (t.contains("15:58")) {
                    R.fail("summarise_logs", "with the model switched off, the answer holds the whole timeline of INC-2041, 210 entries. Keep only the key events: "
                            + "the entries whose key() is true (there are five).", "five lines, from 09:12 to 13:00", shown);
                    return;
                }
                String words = t.lines().filter(l -> !l.matches("^\\W*\\d{2}:\\d{2} .*")).reduce("", (x, y) -> x + " " + y).strip();
                if (words.split("\\s+").length < 4) {
                    R.fail("summarise_logs", "with the model switched off, the key events came, and nothing says why there is no summary. Begin with a sentence: the summary model did not answer.",
                            "a sentence, then the key events", shown);
                    return;
                }
                if (Boolean.TRUE.equals(down.isError())) {
                    R.fail("summarise_logs", "with the model switched off, the key events came, but marked as an error (isError true). The engineer did get an answer: "
                            + "return it with Results.ok.", "isError false", "isError true");
                    return;
                }
                String logged = log.getAll().substring(before);
                if (logged.lines().noneMatch(l -> l.matches(".*\\b(WARN|ERROR)\\b.*") && l.contains("INC-2041"))) {
                    R.fail("summarise_logs", "with the model switched off, the engineer gets the key events. But the people who run Opsdesk hear nothing of it: write one "
                            + "warning to the log (log.warn), with the incident's id and the reason.", "a WARN line with INC-2041", "no such line in the log");
                    return;
                }
                if (!logged.contains("503") && !logged.contains("the fake model is down") && !logged.contains("Exception")) {
                    R.fail("summarise_logs", "the warning in the log names INC-2041, but not why the model failed. Add the exception's message (e.getMessage()), or hand the "
                            + "exception itself to log.warn as its last argument.", "INC-2041 and 503: the fake model is down",
                            logged.lines().filter(l -> l.contains("INC-2041")).findFirst().orElse("").strip());
                    return;
                }
                if (takesContext("SummaryTools", "summarise_incident")) {
                    R.fail("summarise_logs", "everything works, and the request context is still a parameter of the method. Nothing uses it any more: the tool's only parameter is id. Take it out, so that "
                            + "nobody wonders what the client is asked for.", "only id", "McpSyncRequestContext and id");
                    return;
                }
                R.pass("summarise_logs", "summarise_incident works from a client with no sampling: Opsdesk sent its own system prompt and INC-2041's "
                        + "timeline to its model. When the model was down, it answered with the key events, and the reason went to the log.");
            } finally {
                AI.reset();
            }
        });
    }

    /** An answer without the refused name in it, and without the link, which may or may not stand in the list of files. */
    static String withoutNames(String answer, String name) {
        return answer.replace(name, "").replace(name.substring(name.lastIndexOf('/') + 1), "").replace("shortcut.md", "");
    }

    /** Does the method of this tool still take the context of a session? */
    static boolean takesContext(String file, String tool) throws Exception {
        try (var files = java.nio.file.Files.walk(java.nio.file.Path.of("src/main/java"))) {
            for (var f : files.filter(p -> p.getFileName().toString().equals(file + ".java")).toList()) {
                String code = java.nio.file.Files.readString(f).replaceAll("(?s)/\\*.*?\\*/", "").replaceAll("(?m)//.*$", "");
                int at = code.indexOf("\"" + tool + "\"");
                if (at >= 0 && code.substring(at, Math.max(at, code.indexOf('{', code.indexOf("CallToolResult", at)))).contains("McpSyncRequestContext")) return true;
            }
        }
        return false;
    }

    @Test
    void noRoots() {
        R.task("no_roots", () -> {
            try (McpSyncClient c = client()) {
                var ok = call(c, "runbook_file", Map.of("name", "payments-api-settlement.md"));
                if (Boolean.TRUE.equals(ok.isError()) || !text(ok).contains("CHECK-RUNBOOK-TEXT")) {
                    R.fail("no_roots", "a client with no roots asked for payments-api-settlement.md and did not get it. Take the folder from the setting "
                            + "opsdesk.runbook-dir, not from the client. (For this check the setting points to a folder of the check's own.)", "the file's text", text(ok));
                    return;
                }
                String secret = TOP.resolve("secret.txt").toString();
                for (String bad : new String[]{"../secret.txt", secret, "../runbooks-private/salaries.md", "shortcut.md", "."}) {
                    var r = call(c, "runbook_file", Map.of("name", bad));
                    if (text(r).contains("TOP-SECRET") || !Boolean.TRUE.equals(r.isError())) {
                        String why = bad.contains("private") ? "the folder next door, runbooks-private, begins with the same letters as runbooks. Compare the two as "
                                + "Path objects (Path.startsWith compares whole folder names), not as text"
                                : bad.equals(".") ? "it is the folder itself, not a file (Files.isRegularFile tells the difference)"
                                : bad.startsWith("..") ? "\"..\" climbed out of the runbook folder"
                                : bad.startsWith("/") ? "an absolute path replaced the folder (Path.resolve does that)"
                                : "it is a symbolic link: its own name lies inside the folder, the file it leads to does not. Ask for the real path";
                        R.fail("no_roots", "the name " + bad + (bad.equals(".") ? " was accepted: " : " read a file outside the runbook folder: ") + why + ". Refuse it with Results.error.",
                                "isError true, no secret", text(r));
                        return;
                    }
                    if (!text(r).contains("payments-api-settlement.md")) {
                        R.fail("no_roots", "the name " + bad + " was refused, as it should be. Now help the model go on: list the runbook files there are in that answer too.",
                                "an error that lists checkout-gateway-timeouts.md and payments-api-settlement.md", text(r));
                        return;
                    }
                }
                var miss = call(c, "runbook_file", Map.of("name", "storefront.md"));
                if (!Boolean.TRUE.equals(miss.isError()) || !text(miss).contains("payments-api-settlement.md") || !text(miss).contains("checkout-gateway-timeouts.md")) {
                    R.fail("no_roots", "for a file that does not exist, list the files that do, so the model can pick the right one.",
                            "a list with checkout-gateway-timeouts.md and payments-api-settlement.md", text(miss));
                    return;
                }
                if (text(miss).indexOf("checkout-gateway-timeouts.md") > text(miss).indexOf("payments-api-settlement.md")) {
                    R.fail("no_roots", "the two files are there, but not in alphabetical order. Files.list gives them in any order it likes, so sort the names.",
                            "checkout-gateway-timeouts.md, payments-api-settlement.md", text(miss));
                    return;
                }
                String same = withoutNames(text(miss), "storefront.md");
                for (String bad : new String[]{"../secret.txt", secret, "shortcut.md"}) {
                    String said = text(call(c, "runbook_file", Map.of("name", bad)));
                    if (!withoutNames(said, bad).equals(same)) {
                        R.fail("no_roots", "the name " + bad + " gets other words than a file that does not exist. So a stranger learns which defence stopped them, and what is there. Give every refused name "
                                + "one and the same answer.", text(miss), said);
                        return;
                    }
                }
                if (takesContext("RunbookFiles", "runbook_file")) {
                    R.fail("no_roots", "everything works, and the request context is still a parameter of the method. Nothing uses it any more: the tool's only parameter is name. Take it out.",
                            "only name", "McpSyncRequestContext and name");
                    return;
                }
                R.pass("no_roots", "runbook_file reads from the configured folder for any client, and refuses \"..\", an absolute path and a "
                        + "symbolic link that leads outside it; a miss lists the real files.");
            }
        });
    }
}
