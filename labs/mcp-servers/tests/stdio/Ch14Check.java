package com.opsdesk.check;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 9: Opsdesk as a child process, as a host starts it. No Spring context here: the checks start the server. */
class Ch14Check {

    static final JsonMapper JSON = JsonMapper.builder().build();
    static final Path WORK = Path.of("").toAbsolutePath();
    static final Path ERR = Path.of("/tmp/check/stdio-stderr.txt");
    /** A careful host (the official TypeScript and Python libraries) passes only these on; the rest stands under "env". */
    static final Set<String> PASSED_ON = Set.of("HOME", "LOGNAME", "PATH", "SHELL", "TERM", "USER");
    static final String INIT = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{\"protocolVersion\":\"2025-11-25\","
            + "\"capabilities\":{},\"clientInfo\":{\"name\":\"check\",\"version\":\"1\"}}}";

    /** A server started over stdio; every stdout line goes into a queue. */
    static final class Server implements AutoCloseable {
        final Process p;
        final LinkedBlockingQueue<String> lines = new LinkedBlockingQueue<>();
        final OutputStream in;

        Server(List<String> command, File dir, Map<String, String> env) throws Exception {
            var b = new ProcessBuilder(command).directory(dir).redirectError(ERR.toFile());
            b.environment().keySet().retainAll(PASSED_ON);
            b.environment().putAll(env);
            p = b.start();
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

        /** The next stdout line within the timeout, or null (at once when the server has ended and wrote nothing more). */
        String next(int seconds) throws InterruptedException {
            for (int i = 0; i < seconds * 5; i++) {
                String l = lines.poll(200, TimeUnit.MILLISECONDS);
                if (l != null) return l;
                if (!p.isAlive()) return lines.poll(500, TimeUnit.MILLISECONDS);
            }
            return null;
        }

        /** Why the server did not answer, in its own words from stderr if it wrote any. */
        String silence(String what) throws Exception {
            boolean ended = p.waitFor(1, TimeUnit.SECONDS);
            String own = !Files.exists(ERR) ? "" : Files.readAllLines(ERR).stream()
                    .filter(l -> !l.isBlank() && !l.startsWith("WARNING") && !l.startsWith("Picked up")).findFirst().orElse("");
            return (ended ? "the server ended before it answered" : what) + (own.isEmpty() ? "" : ". It wrote on stderr: \"" + cut(own) + "\"");
        }

        /** The ports on which this very process listens. */
        Set<Integer> ports() {
            var inodes = new HashSet<String>();
            try (var fds = Files.list(Path.of("/proc/" + p.pid() + "/fd"))) {
                for (Path fd : fds.toList()) {
                    try {
                        String to = Files.readSymbolicLink(fd).toString();
                        if (to.startsWith("socket:[")) inodes.add(to.substring(8, to.length() - 1));
                    } catch (Exception gone) {
                        // closed in the meantime
                    }
                }
            } catch (Exception e) {
                return Set.of();
            }
            var ports = new TreeSet<Integer>();
            for (String table : List.of("tcp", "tcp6")) {
                try {
                    for (String row : Files.readAllLines(Path.of("/proc/" + p.pid() + "/net/" + table))) {
                        String[] c = row.trim().split("\\s+");
                        if (c.length > 9 && c[3].equals("0A") && inodes.contains(c[9])) ports.add(Integer.parseInt(c[1].substring(c[1].lastIndexOf(':') + 1), 16));
                    }
                } catch (Exception e) {
                    // no such table
                }
            }
            return ports;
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

    /** A line for the learner: not too long, and with the paths of their folder instead of this copy's. */
    static String cut(String s) {
        if (s == null) return "(nothing)";
        String own = s.replace(WORK.toString(), "/workspace/09-stdio");
        return own.length() > 200 ? own.substring(0, 200) + "..." : own;
    }

    /** Says hello and calls one tool; returns null when every stdout line was a JSON-RPC message, else what went wrong. */
    static String talk(Server s, String tool, String args, StringBuilder toolText) throws Exception {
        try {
            s.send(INIT);
        } catch (java.io.IOException e) {
            s.p.waitFor(5, TimeUnit.SECONDS);
        }
        String first = s.next(45);
        if (first == null) return s.silence("the server wrote nothing on stdout within 45 seconds");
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
        return s.silence("no answer to tools/call " + tool + " within 30 seconds");
    }

    /** With the console switched off, the reason of a failed start stands in the log file. */
    static String fromTheLog(Path log) {
        try {
            var lines = Files.readAllLines(log).stream().map(String::strip).toList();
            String why = lines.stream().filter(l -> l.startsWith("Property:") || l.startsWith("Value:") || l.startsWith("Reason:")).reduce((a, b) -> a + " " + b)
                    .orElse(lines.stream().filter(l -> l.startsWith("Caused by:")).reduce((a, b) -> b).orElse(""));
            return why.isEmpty() ? " (" + log + " may say why.)" : " Its log says: " + cut(why);
        } catch (Exception e) {
            return " Look at the values in application-stdio.properties: a word that Spring Boot does not know ends the start.";
        }
    }

    @Test
    void cleanStdout() {
        R.task("clean_stdout", () -> {
            var cmd = List.of(Path.of(System.getProperty("java.home"), "bin", "java").toString(), "-Xmx256m",
                    "-cp", System.getProperty("java.class.path"), "com.opsdesk.OpsdeskApplication",
                    "--spring.profiles.active=stdio", "--opsdesk.runbook-dir=" + WORK.resolve("runbooks"), "--check.error-line=true");
            Path logFile = Path.of("/tmp/opsdesk-stdio.log");
            Files.deleteIfExists(logFile);
            try (var s = new Server(cmd, WORK.toFile(), Map.of())) {
                var text = new StringBuilder();
                String problem = talk(s, "export_logs", "{\"service\":\"CHECKOUT\",\"hours\":1}", text);
                if (problem != null && problem.startsWith("NOTJSON ")) {
                    R.fail("clean_stdout", "a line on stdout was not a JSON-RPC message, so a host stops reading. In application-stdio.properties, keep "
                            + "every log line off the console: the lesson's table names the setting that decides what the console shows.",
                            "only JSON-RPC lines", cut(problem.substring(8)));
                    return;
                }
                if (problem != null) {
                    R.fail("clean_stdout", problem + "." + fromTheLog(logFile));
                    return;
                }
                if (!text.toString().contains("Exported")) {
                    R.fail("clean_stdout", "export_logs over stdio did not answer as expected.", "Exported ...", cut(text.toString()));
                    return;
                }
                // The answer can come a moment before Opsdesk has finished starting, and a web server is among the last things to start.
                for (int i = 0; i < 100 && s.ports().isEmpty(); i++) {
                    if (Files.exists(logFile) && Files.readString(logFile).contains(ErrorProbe.TEXT)) break;
                    if (!Files.exists(logFile) && i > 40) break;
                    Thread.sleep(200);
                }
                var ports = s.ports();
                if (!ports.isEmpty()) {
                    R.fail("clean_stdout", "stdout is clean, but the stdio server also started a web server: it listens on port " + ports.iterator().next()
                            + ". A stdio server listens on no port: tell Spring Boot in application-stdio.properties to start none.", "no open port", "port " + ports.iterator().next());
                    return;
                }
                // By now an error line was logged as well (ErrorProbe). It must not be on stdout either.
                s.send("{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/list\"}");
                for (String l = s.next(20); l != null; l = s.next(20)) {
                    JsonNode m = json(l);
                    if (m == null) {
                        R.fail("clean_stdout", "stdout was clean until something went wrong: then an ERROR line appeared on it, and a host stops reading. No log line "
                                + "may reach the console, whatever its level.", "only JSON-RPC lines", cut(l));
                        return;
                    }
                    if (m.path("id").asInt(-1) == 3) break;
                }
                if (!Files.exists(logFile) || !Files.readString(logFile).contains("ExportTools")) {
                    R.fail("clean_stdout", "stdout is clean, but the log lines are lost: export_logs writes one line for each export, and " + logFile
                            + (Files.exists(logFile) ? " does not hold it." : " was not written.") + " Send the log to that file in application-stdio.properties.",
                            "the log line of export_logs in " + logFile, Files.exists(logFile) ? "a log file without it" : "no such file");
                    return;
                }
                // The same settings in the main file would switch off the HTTP server for everybody.
                var main = new java.util.Properties();
                Path file = WORK.resolve("src/main/resources/application.properties");
                if (Files.exists(file)) {
                    try (var in = Files.newInputStream(file)) {
                        main.load(in);
                    }
                }
                var misplaced = List.of("spring.main.web-application-type", "logging.threshold.console").stream()
                        .filter(k -> List.of("none", "off").contains(main.getProperty(k, "").strip().toLowerCase())).toList();
                if (!misplaced.isEmpty()) {
                    R.fail("clean_stdout", "over stdio everything is right, but " + String.join(" and ", misplaced) + (misplaced.size() > 1 ? " stand" : " stands") + " in application.properties, and that file counts for every start. The "
                            + "Opsdesk on port 8080 would " + (misplaced.contains("spring.main.web-application-type") ? "open no port any more" : "write no log line on its console any more")
                            + ". Settings for stdio alone belong in application-stdio.properties.", "in application-stdio.properties", "in application.properties");
                    return;
                }
                R.pass("clean_stdout", "Started with the stdio profile, Opsdesk wrote only JSON-RPC on stdout: the hello, then export_logs's "
                        + "answer. Its log line, and an error line that the check made up, are in the log file. No port was opened.");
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
                R.fail("host_config", "mcp.json is not valid JSON" + where + ". Look just before that place: a comma or a quote is missing there, or a comma stands behind "
                        + "the last item.");
                return;
            }
            if (!server.isObject() || server.path("command").asString("").isEmpty()) {
                R.fail("host_config", "mcp.json needs mcpServers.opsdesk with a command and args.");
                return;
            }
            var cmd = new ArrayList<String>();
            cmd.add(server.path("command").asString());
            for (JsonNode a : server.path("args")) cmd.add(a.asString().replace("/workspace/09-stdio", WORK.toString()));
            var env = new java.util.HashMap<String, String>();
            server.path("env").properties().forEach(e -> env.put(e.getKey(), e.getValue().asString("").replace("/workspace/09-stdio", WORK.toString())));
            String all = server.path("command").asString() + " " + server.path("args");
            if (java.util.regex.Pattern.compile("(^|[^A-Za-z0-9])sk-[A-Za-z0-9_-]{16,}").matcher(all + " " + server.path("env")).find()) {
                R.fail("host_config", "mcp.json seems to contain an API key. This file is shared and copied, so no key may stand in it. Name the variable instead, "
                        + "like ${OPENAI_API_KEY}, which some hosts fill in, or let the server read the key from a file that only you can read.");
                return;
            }
            if (!Files.exists(WORK.resolve("target/opsdesk-1.0.0.jar"))) {
                R.fail("host_config", "the jar could not be built for the check: run mvn -q -o package -DskipTests in 09-stdio to see why.");
                return;
            }
            Server started;
            try {
                started = new Server(cmd, new File("/tmp"), env);
            } catch (java.io.IOException e) {
                R.fail("host_config", "the program \"" + cmd.get(0) + "\" could not be started. The key command names the program alone, java; everything after it goes "
                        + "into args.", "java", cmd.get(0));
                return;
            }
            try (var s = started) {
                var text = new StringBuilder();
                String problem = talk(s, "runbook_file", "{\"name\":\"payments-api-settlement.md\"}", text);
                String err = Files.exists(ERR) ? Files.readString(ERR) : "";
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
                    boolean oneString = cmd.stream().skip(1).anyMatch(a -> a.startsWith("-jar "));
                    R.fail("host_config", problem + "." + (oneString ? " The args are one long string, so java takes all of it for the name of one option. Each argument is an "
                            + "item of its own in the list, -jar and the path too." : ""), "each argument on its own", all);
                    return;
                }
                if (!text.toString().contains("settlement batch stuck")) {
                    R.fail("host_config", "Opsdesk started, but runbook_file could not read the runbooks. A host starts Opsdesk from its own folder, so the setting "
                            + "opsdesk.runbook-dir needs the folder's absolute path, /workspace/09-stdio/runbooks. In args it is --opsdesk.runbook-dir=...",
                            "the settlement runbook", cut(text.toString()));
                    return;
                }
                R.pass("host_config", "Started exactly as mcp.json says, from /tmp like a host would, Opsdesk answered over stdio and found its runbooks.");
            }
        });
    }
}
