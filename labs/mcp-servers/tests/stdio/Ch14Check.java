package com.opsdesk.check;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 9: Opsdesk as a child process, as a host starts it. No Spring context here: the checks start the server. */
class Ch14Check {

    static final JsonMapper JSON = JsonMapper.builder().build();
    static final Path WORK = Path.of("").toAbsolutePath();
    static final String INIT = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{\"protocolVersion\":\"2025-11-25\","
            + "\"capabilities\":{},\"clientInfo\":{\"name\":\"check\",\"version\":\"1\"}}}";

    /** A server started over stdio; every stdout line goes into a queue. */
    static final class Server implements AutoCloseable {
        final Process p;
        final LinkedBlockingQueue<String> lines = new LinkedBlockingQueue<>();
        final OutputStream in;

        Server(List<String> command, File dir) throws Exception {
            p = new ProcessBuilder(command).directory(dir).redirectError(new File("/tmp/check/stdio-stderr.txt")).start();
            in = p.getOutputStream();
            Thread t = new Thread(() -> {
                try (var r = new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
                    String l;
                    while ((l = r.readLine()) != null) lines.add(l);
                } catch (Exception ignored) {
                }
            });
            t.setDaemon(true);
            t.start();
        }

        void send(String json) throws Exception {
            in.write((json + "\n").getBytes(StandardCharsets.UTF_8));
            in.flush();
        }

        /** The next stdout line within the timeout, or null. */
        String next(int seconds) throws InterruptedException {
            return lines.poll(seconds, TimeUnit.SECONDS);
        }

        public void close() {
            p.destroyForcibly();
        }
    }

    static JsonNode json(String line) {
        try {
            JsonNode n = JSON.readTree(line);
            return n.isObject() ? n : null;
        } catch (Exception e) {
            return null;
        }
    }

    static String cut(String s) {
        return s == null ? "(nothing)" : s.length() > 160 ? s.substring(0, 160) + "..." : s;
    }

    /** Says hello and calls one tool; returns null when every stdout line was a JSON-RPC message, else what went wrong. */
    static String talk(Server s, String tool, String args, StringBuilder toolText) throws Exception {
        try {
            s.send(INIT);
        } catch (java.io.IOException e) {
            s.p.waitFor(5, TimeUnit.SECONDS);
            return "the server stopped as soon as it started";
        }
        String first = s.next(45);
        if (first == null) return "the server wrote nothing on stdout within 45 seconds (it may have failed to start: see /tmp/check/stdio-stderr.txt in the Output)";
        JsonNode n = json(first);
        if (n == null || n.path("id").asInt(-1) != 1) return "NOTJSON " + first;
        s.send("{\"jsonrpc\":\"2.0\",\"method\":\"notifications/initialized\"}");
        s.send("{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"" + tool + "\",\"arguments\":" + args + "}}");
        String line;
        while ((line = s.next(30)) != null) {
            JsonNode m = json(line);
            if (m == null) return "NOTJSON " + line;
            if (m.path("id").asInt(-1) == 2) {
                for (JsonNode c : m.path("result").path("content")) toolText.append(c.path("text").asString(""));
                return null;
            }
        }
        return "no answer to tools/call " + tool + " within 30 seconds";
    }

    static boolean portOpen(int port) {
        try (Socket ignored = new Socket("127.0.0.1", port)) {
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @Test
    void cleanStdout() {
        R.task("clean_stdout", () -> {
            var cmd = List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(), "-Xmx256m",
                    "-cp", System.getProperty("java.class.path"), "com.opsdesk.OpsdeskApplication",
                    "--spring.profiles.active=stdio", "--opsdesk.runbook-dir=" + WORK.resolve("runbooks"));
            Path logFile = Path.of("/tmp/opsdesk-stdio.log");
            Files.deleteIfExists(logFile);
            try (var s = new Server(cmd, WORK.toFile())) {
                var text = new StringBuilder();
                String problem = talk(s, "export_logs", "{\"service\":\"CHECKOUT\",\"hours\":1}", text);
                if (problem != null && problem.startsWith("NOTJSON ")) {
                    R.fail("clean_stdout", "a line on stdout was not a JSON-RPC message, so a host stops reading. In application-stdio.properties, keep "
                            + "every log line off the console: the lesson's table names the setting that decides what the console shows.",
                            "only JSON-RPC lines", cut(problem.substring(8)));
                    return;
                }
                if (problem != null) {
                    R.fail("clean_stdout", problem + ".");
                    return;
                }
                if (!text.toString().contains("Exported")) {
                    R.fail("clean_stdout", "export_logs over stdio did not answer as expected.", "Exported ...", cut(text.toString()));
                    return;
                }
                if (portOpen(8080)) {
                    R.fail("clean_stdout", "stdout is clean, but the stdio server also started a web server on port 8080. A stdio server listens on no port: "
                            + "tell Spring Boot in application-stdio.properties to start none.");
                    return;
                }
                if (!Files.exists(logFile) || !Files.readString(logFile).contains("ExportTools")) {
                    R.fail("clean_stdout", "stdout is clean, but the log lines are lost: export_logs writes one line for each export, and " + logFile
                            + (Files.exists(logFile) ? " does not hold it." : " was not written.") + " Send the log to that file in application-stdio.properties.",
                            "the log line of export_logs in " + logFile, Files.exists(logFile) ? "a log file without it" : "no such file");
                    return;
                }
                R.pass("clean_stdout", "Started with the stdio profile, Opsdesk wrote only JSON-RPC on stdout: the hello, then export_logs's "
                        + "answer, with its log line in the log file instead. No port was opened.");
            }
        });
    }

    @Test
    void hostConfig() {
        R.task("host_config", () -> {
            Path config = WORK.resolve("mcp.json");
            JsonNode server;
            try {
                server = JSON.readTree(Files.readString(config)).path("mcpServers").path("opsdesk");
            } catch (Exception e) {
                String where = "";
                if (e instanceof tools.jackson.core.JacksonException j && j.getLocation() != null) {
                    where = " (line " + j.getLocation().getLineNr() + ", column " + j.getLocation().getColumnNr() + ": " + cut(j.getOriginalMessage()) + ")";
                }
                R.fail("host_config", "mcp.json is not valid JSON" + where + ". Look for a missing comma or quote just before that place.");
                return;
            }
            if (!server.isObject() || server.path("command").asString("").isEmpty()) {
                R.fail("host_config", "mcp.json needs mcpServers.opsdesk with a command and args.");
                return;
            }
            var cmd = new ArrayList<String>();
            cmd.add(server.path("command").asString());
            for (JsonNode a : server.path("args")) cmd.add(a.asString().replace("/workspace/09-stdio", WORK.toString()));
            String all = String.join(" ", cmd);
            if (java.util.regex.Pattern.compile("(^|[^A-Za-z0-9])sk-[A-Za-z0-9_-]{16,}").matcher(all + " " + server.path("env")).find()) {
                R.fail("host_config", "mcp.json seems to contain an API key. Never put secrets in a host's config file; pass them from the environment.");
                return;
            }
            if (!Files.exists(WORK.resolve("target/opsdesk-1.0.0.jar"))) {
                R.fail("host_config", "the jar could not be built for the check: run mvn -q -o package -DskipTests in 09-stdio to see why.");
                return;
            }
            try (var s = new Server(cmd, new File("/tmp"))) {
                var text = new StringBuilder();
                String problem = talk(s, "runbook_file", "{\"name\":\"payments-api-settlement.md\"}", text);
                String err = Files.exists(Path.of("/tmp/check/stdio-stderr.txt")) ? Files.readString(Path.of("/tmp/check/stdio-stderr.txt")) : "";
                if (problem != null && err.contains("Unable to access jarfile")) {
                    R.fail("host_config", "java could not find the jar. A host starts Opsdesk from its own folder, not yours: give the jar's absolute path, "
                            + "/workspace/09-stdio/target/opsdesk-1.0.0.jar.", "an absolute path", all);
                    return;
                }
                if (problem != null && problem.startsWith("NOTJSON ")) {
                    R.fail("host_config", "Opsdesk wrote something that is not JSON-RPC on stdout: start it with the stdio profile "
                            + "(--spring.profiles.active=stdio), and finish clean_stdout first.", "only JSON-RPC lines", cut(problem.substring(8)));
                    return;
                }
                if (problem != null) {
                    R.fail("host_config", problem + ".", "", all);
                    return;
                }
                if (!text.toString().contains("settlement batch stuck")) {
                    R.fail("host_config", "runbook_file could not read the runbooks: started from another folder, the relative folder \"runbooks\" "
                            + "points nowhere. Add --opsdesk.runbook-dir=/workspace/09-stdio/runbooks to the args.", "the settlement runbook", cut(text.toString()));
                    return;
                }
                R.pass("host_config", "Started exactly as mcp.json says, from /tmp like a host would, Opsdesk answered over stdio and found its runbooks.");
            }
        });
    }
}
