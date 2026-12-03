package com.opsdesk.check;

import java.io.File;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 2: wire.sh, the learner's MCP client in curl, run against Opsdesk. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch02Check {

    @LocalServerPort
    int port;

    record Run(int code, String out) {}

    Run wire(String... args) throws Exception {
        var cmd = new java.util.ArrayList<String>(java.util.List.of("bash", "wire.sh"));
        cmd.addAll(java.util.List.of(args));
        var pb = new ProcessBuilder(cmd).redirectErrorStream(true);
        pb.environment().put("MCP_URL", "http://127.0.0.1:" + port + "/mcp");
        Process p = pb.start();
        if (!p.waitFor(20, TimeUnit.SECONDS)) {
            p.destroyForcibly();
            return new Run(-1, "(wire.sh did not finish in 20 seconds)");
        }
        return new Run(p.exitValue(), new String(p.getInputStream().readAllBytes()).strip());
    }

    static final Path SESSION = Path.of(".session");

    static String session() throws Exception {
        return Files.exists(SESSION) ? Files.readString(SESSION).strip() : "";
    }

    int statusFor(String session) throws Exception {
        var req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/mcp"))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream")
                .header("Mcp-Session-Id", session)
                .POST(HttpRequest.BodyPublishers.ofString("{\"jsonrpc\":\"2.0\",\"id\":9,\"method\":\"tools/list\"}")).build();
        return HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).statusCode();
    }

    @Test
    void wireScript() {
        R.task("wire_script", () -> {
            if (!new File("wire.sh").exists()) {
                R.fail("wire_script", "wire.sh is missing from the chapter folder.");
                return;
            }
            Files.deleteIfExists(SESSION);
            Run r = wire("search_incidents", "{\"service\":\"checkout\"}");
            if (r.code() != 0 || !r.out().contains("INC-2041")) {
                R.fail("wire_script", "bash wire.sh search_incidents '{\"service\":\"checkout\"}' should print checkout's incidents and exit 0. "
                        + "First new_session: initialize, read the Mcp-Session-Id header, send notifications/initialized, print the id; "
                        + "then show: print the result's text.", "INC-2041 ... (exit 0)", r.out() + " (exit " + r.code() + ")");
                return;
            }
            Files.deleteIfExists(SESSION);
            Run quiet = wire("search_incidents", "{\"service\":\"no such service\"}");
            if (quiet.code() != 0 || !quiet.out().contains("no such service")) {
                R.fail("wire_script", "arguments with spaces in them must reach the server intact.", "No open incidents for no such service.", quiet.out());
                return;
            }
            Files.deleteIfExists(SESSION);
            Run bad = wire("reboot_everything", "{}");
            if (bad.code() == 0 || !bad.out().contains("-32602")) {
                R.fail("wire_script", "for a tool the server does not have, the answer is a JSON-RPC error. show must print "
                        + "\"error <code>: <message>\" and exit 1.", "error -32602: Unknown tool ... (exit 1)", bad.out() + " (exit " + bad.code() + ")");
                return;
            }
            R.pass("wire_script", "Your 40 lines of curl speak MCP: initialize, the session header, the initialized notification, "
                    + "a tools/call in either answer format, and JSON-RPC errors shown as errors.");
        });
    }

    @Test
    void sessionReuse() {
        R.task("session_reuse", () -> {
            if (!new File("wire.sh").exists()) {
                R.fail("session_reuse", "wire.sh is missing from the chapter folder.");
                return;
            }
            Files.deleteIfExists(SESSION);
            Run first = wire("search_incidents", "{\"service\":\"search\"}");
            String s1 = session();
            if (first.code() != 0 || s1.isEmpty()) {
                R.fail("session_reuse", "after a successful run, the session id should be saved in .session (finish wire_script first).",
                        "a session id in .session", s1.isEmpty() ? "(no .session)" : s1);
                return;
            }
            wire("search_incidents", "{\"service\":\"checkout\"}");
            if (!s1.equals(session())) {
                R.fail("session_reuse", "a second run started a new session instead of reusing the one in .session.", s1, session());
                return;
            }
            Files.writeString(SESSION, "stale-session-from-yesterday\n");
            Run stale = wire("search_incidents", "{\"service\":\"payments-api\"}");
            if (stale.code() != 0 || !stale.out().contains("INC-2038")) {
                R.fail("session_reuse", "with a session the server no longer knows, it answers 404. Start a new session then, save it, "
                        + "and send the request once more.", "INC-2038 ...", stale.out());
                return;
            }
            String s2 = session();
            if (s2.equals("stale-session-from-yesterday") || s2.isEmpty()) {
                R.fail("session_reuse", "after recovering from a 404, save the new session id in .session.", "a new id", s2);
                return;
            }
            Run end = wire("--end");
            if (Files.exists(SESSION)) {
                R.fail("session_reuse", "bash wire.sh --end should remove .session.");
                return;
            }
            int after = statusFor(s2);
            if (after != 404) {
                R.fail("session_reuse", "bash wire.sh --end should end the session on the server too: send DELETE with the Mcp-Session-Id "
                        + "header. The server still knows it.", "404 for the ended session", String.valueOf(after));
                return;
            }
            R.pass("session_reuse", "wire.sh keeps its session between runs, starts a new one when the server answers 404 (as the "
                    + "specification requires), and ends it with DELETE when asked: the whole session lifecycle, by hand.");
        });
    }
}
