package com.setu.check;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

import com.setu.RailClient;

import dev.langchain4j.agent.tool.ToolExecutionRequest;
import dev.langchain4j.mcp.client.DefaultMcpClient;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.mcp.client.transport.stdio.StdioMcpTransport;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

class Ch21Check {

    static final String CP = System.getProperty("java.class.path");
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final String GREETING = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{\"protocolVersion\":\"2025-06-18\",\"capabilities\":{},\"clientInfo\":{\"name\":\"check\",\"version\":\"1\"}}}\n";
    static final String CALL = "{\"jsonrpc\":\"2.0\",\"method\":\"notifications/initialized\"}\n"
            + "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"fare\",\"arguments\":{\"destination\":\"Ratnagiri\"}}}\n";
    static final String END = "\0";

    /**
     * RailMcpServer as a client meets it: Check starts it, sends the first message by hand, and then one call of the tool fare.
     *
     * @param answer      the server's answer to it, or null when none came
     * @param other       every line on standard output that is no JSON
     * @param error       the first line of a Java error on standard error, or null
     * @param endedEarly  the server ended although its client was still connected
     * @param endsWithClient  the server ended soon after its client had closed the connection
     */
    record Talk(JsonNode answer, List<String> other, String error, boolean endedEarly, boolean endsWithClient) {

        boolean works() {
            return answer != null && !endedEarly;
        }

        /** It runs and says nothing: it is not connected to its streams, or this computer is very busy. */
        boolean silent() {
            return answer == null && !endedEarly && other.isEmpty();
        }
    }

    static Talk talk;

    static synchronized Talk talk() throws Exception {
        if (talk != null) return talk;
        Path errors = Files.createTempFile("server", ".err");
        Process server = new ProcessBuilder("java", "-cp", CP, "com.setu.RailMcpServer").redirectError(errors.toFile()).start();
        BlockingQueue<String> lines = new LinkedBlockingQueue<>();
        Thread.ofPlatform().daemon().start(() -> {
            try (var out = server.inputReader()) {
                out.lines().forEach(lines::add);
            } catch (IOException | RuntimeException e) {
                // the server is gone: nothing more to read
            }
            lines.add(END);
        });
        JsonNode answer = null;
        List<String> other = new ArrayList<>();
        boolean endedEarly;
        boolean endsWithClient;
        try {
            var in = server.outputWriter();
            try {
                in.write(GREETING);
                in.flush();
            } catch (IOException e) {
                // the server ended before it read anything: the empty output says the same
            }
            String line = lines.poll(15, TimeUnit.SECONDS);
            while (line != null && !line.equals(END) && (answer = message(line)) == null) {
                other.add(line);
                line = lines.poll(15, TimeUnit.SECONDS);
            }
            if (answer != null) {   // a tool that prints does so only when it is called
                try {
                    in.write(CALL);
                    in.flush();
                } catch (IOException e) {
                    // the server has ended: endedEarly says so
                }
                line = lines.poll(15, TimeUnit.SECONDS);
                while (line != null && !line.equals(END) && (message(line) == null || message(line).path("id").asInt(0) != 2)) {
                    if (message(line) == null) other.add(line);
                    line = lines.poll(15, TimeUnit.SECONDS);
                }
            }
            endedEarly = server.waitFor(answer == null ? 0 : 700, TimeUnit.MILLISECONDS) || END.equals(line);
            try {
                in.close();
            } catch (IOException e) {
                // gone already
            }
            endsWithClient = server.waitFor(5, TimeUnit.SECONDS);
        } finally {
            server.destroyForcibly();
        }
        for (String line = lines.poll(2, TimeUnit.SECONDS); line != null && !line.equals(END); line = lines.poll(2, TimeUnit.SECONDS)) {
            if (message(line) == null) other.add(line);
        }
        String error = Files.readString(errors).lines().filter(l -> l.startsWith("Exception in thread") || l.startsWith("Error: ")).findFirst().orElse(null);
        talk = new Talk(answer, other.stream().filter(l -> !l.isBlank()).toList(), error, endedEarly, endsWithClient);
        return talk;
    }

    /** A line of the server as a JSON object, or null when it is something else. */
    static JsonNode message(String line) {
        try {
            JsonNode node = JSON.readTree(line);
            return node != null && node.isObject() ? node : null;
        } catch (JacksonException e) {
            return null;
        }
    }

    /** main that only sleeps for some seconds and then ends: a client that stays longer loses its server. A sleep in a loop, or one without an end, is fine. */
    static boolean sleepsOnce() throws IOException {
        String code = Files.readString(Path.of("src/main/java/com/setu/RailMcpServer.java")).replaceAll("(?s)/\\*.*?\\*/|//[^\n]*", "");
        return code.matches("(?s).*\\bsleep\\s*\\(.*") && !code.matches("(?s).*(\\b(while|for)\\s*\\(|MAX_VALUE|ofDays|DAYS|awaitClose\\s*\\(|\\bjoin\\s*\\(|\\bawait\\s*\\().*");
    }

    static String cut(String text, int length) {
        return text.length() > length ? text.substring(0, length) + "..." : text;
    }

    @Test
    void mcpServer() {
        R.task("mcp_server", () -> {
            Talk t = talk();
            String glued = t.other().stream().filter(l -> l.contains("\"jsonrpc\"")).findFirst().orElse(null);
            if (glued != null) {
                R.fail("mcp_server", "Your server wrote text of its own without a line end, so its answer stands behind it on the same line, and no client can read that answer. Only MCP messages may go to standard output. Write your own lines with System.err.println.",
                        "a line that is one JSON message: {\"id\":1, ...}", cut(glued, 90));
                return;
            }
            if (t.answer() == null && t.error() != null) {
                R.fail("mcp_server", "RailMcpServer stopped with an error before it answered its client. " + t.error());
                return;
            }
            if (t.endedEarly()) {
                R.fail("mcp_server", t.answer() == null
                        ? "RailMcpServer ended at once, and its client got no answer. Its main must make an McpServer with RailTools, connect it to standard input and output, and then wait: when main is over, the program ends."
                        : "RailMcpServer answered the first message and then ended, although its client was still connected. When main is over, the program ends: let main wait after it has connected the server.");
                return;
            }
            if (!t.other().isEmpty()) {
                R.fail("mcp_server", "Your server answers, but it also wrote text of its own on standard output. Only MCP messages may go there: LangChain4j's client skips such a line, another client stops. Take the line out, or write it with System.err.println.",
                        "only lines that are MCP messages", cut(t.other().getFirst(), 90));
                return;
            }
            if (sleepsOnce()) {
                R.fail("mcp_server", "Your main sleeps for a fixed time and then ends, and a client that stays longer loses its server. Let main wait until the client has gone: the transport has a method for that.");
                return;
            }
            McpClient client;
            try {
                client = DefaultMcpClient.builder().key("check")
                        .initializationTimeout(Duration.ofSeconds(t.silent() ? 10 : 20))   // the client asks twice
                        .transport(StdioMcpTransport.builder().command(List.of("java", "-cp", CP, "com.setu.RailMcpServer")).build())
                        .build();
            } catch (RuntimeException e) {
                R.fail("mcp_server", "RailMcpServer is running, but it never answered as an MCP server. Its main must make an McpServer with RailTools and connect it to the program's own standard input and output.");
                return;
            }
            try (client) {
                List<String> names = client.listTools().stream().map(s -> s.name()).toList();
                if (!names.contains("fare") || !names.contains("nextDate")) {
                    R.fail("mcp_server", "The server answers, but offers " + names + ": pass new RailTools() to the McpServer.", "[fare, nextDate]", names.toString());
                    return;
                }
                String fare = client.executeTool(ToolExecutionRequest.builder().id("1").name("fare").arguments("{\"destination\": \"Ratnagiri\"}").build()).resultText();
                if (!"420".equals(fare.strip())) {
                    R.fail("mcp_server", "fare(Ratnagiri) over MCP should be 420.", "420", fare);
                    return;
                }
            }
            JsonNode info = t.answer() == null ? null : t.answer().at("/result/serverInfo");
            if (info != null && !(info.path("name").asString("").equals("sahyadri-rail") && info.path("version").asString("").equals("1.0.0"))) {
                R.fail("mcp_server", "The server works and offers its tools, but it introduces itself with another name or version. Put them in the McpImplementation that you give to the server.",
                        "name sahyadri-rail, version 1.0.0", "name " + info.path("name").asString("(none)") + ", version " + info.path("version").asString("(none)"));
                return;
            }
            String more = !t.endsWithClient() ? " One thing to know: it keeps running when its client has gone. With awaitClose() on the transport it would end too." : "";
            R.pass("mcp_server", "Your Java tools, served over MCP: any MCP client can now ask Sahyadri Rail for fares and dates." + more);
        });
    }

    /** The classpath with one more entry, a folder that does not exist: its name shows whether the client used its parameter. */
    static final String GIVEN = CP + java.io.File.pathSeparator + "/check/given-to-connect";

    /** true when a RailMcpServer runs that was started without the classpath that connect got: neither in its command (-cp) nor in its environment (the variable CLASSPATH). */
    static boolean parameterIgnored() {
        return ProcessHandle.current().descendants().anyMatch(p -> {
            try {
                String command = Started.proc(p, "cmdline");
                return command.contains("com.setu.RailMcpServer") && !(command + Started.proc(p, "environ")).contains("/check/given-to-connect");
            } catch (IOException e) {
                return false;
            }
        });
    }

    /** connect(GIVEN); its own start, com.setu.Setu, would start itself again and again, so that program is stopped. */
    static McpClient connect(int seconds) throws Exception {
        return Started.get(() -> RailClient.connect(GIVEN), seconds, "com.setu.Setu");
    }

    /** The command that connect started, with short names for the long classpaths. */
    static String command() {
        return Started.command == null ? null : Started.command.replace(GIVEN, "<the classpath>").replace(CP, "<java.class.path>");
    }

    @Test
    void ownServerClient() {
        R.task("own_server_client", () -> {
            Talk first = talk();
            boolean serverWorks = first.works();
            McpClient client;
            try {
                client = connect(serverWorks ? 80 : first.silent() ? 20 : 5);
            } catch (Exception e) {
                if (!serverWorks) {
                    R.fail("own_server_client", "RailClient.connect needs a server that answers, and RailMcpServer does not answer yet. Finish the task before this one (mcp_server) first.");
                    return;
                }
                String right = "\"java\" \"-cp\" \"<the classpath>\" \"com.setu.RailMcpServer\"";
                if (command() != null && command().contains("com.setu.Setu\"")) {
                    R.fail("own_server_client", "RailClient.connect starts the program com.setu.Setu. That one calls connect again, which starts it again, without an end. The server is the class com.setu.RailMcpServer.", right, command());
                    return;
                }
                boolean silent = e instanceof Started.Ended || e instanceof TimeoutException || String.valueOf(e.getCause()).contains("Timeout");
                if (!silent && !String.valueOf(R.cause(e)).contains("Cannot run program")) {
                    R.fail("own_server_client", "Your server works, but RailClient.connect did not make a client: " + R.stopped(e) + ". A client needs a transport that starts your server, and its key.");
                    return;
                }
                R.fail("own_server_client", "Your server works, but " + (e instanceof Started.Ended ? "the program that RailClient.connect started ended at once." : silent ? "the program that RailClient.connect started never answered." : "the program of your command cannot be started.")
                        + " Look at the command: java, -cp, the classpath and com.setu.RailMcpServer, each as its own element of the list.",
                        right, command() != null ? command() : cut(R.shortError(R.cause(e)).replace(GIVEN, "<the classpath>"), 200));
                return;
            }
            if (client == null) {
                R.fail("own_server_client", "RailClient.connect returned null. First build a transport that starts your server with java, then a client that uses the transport.");
                return;
            }
            try (client) {
                List<String> names;
                try {
                    names = client.listTools().stream().map(t -> t.name()).toList();
                } catch (IllegalStateException e) {
                    R.fail("own_server_client", "The client that connect returned is closed already. A try (...) block closes its client when the block ends. Build the client without one: Setu.java closes it when it is done.",
                            "an open client", R.shortError(e));
                    return;
                }
                if (!names.contains("fare") && command() != null && !command().contains("RailMcpServer")) {
                    R.fail("own_server_client", "Your client is connected, but to another program than your server. Start the class com.setu.RailMcpServer with java.", "\"java\" \"-cp\" \"<the classpath>\" \"com.setu.RailMcpServer\"", command());
                    return;
                }
                if (!names.contains("fare")) {
                    R.fail("own_server_client", "Your client is connected, but the server offers it no tool fare. Give the tools of RailTools to the server first (the task before this one, mcp_server).", "[fare, nextDate]", names.toString());
                    return;
                }
                if (parameterIgnored()) {
                    R.fail("own_server_client", "The client works in this check, but it does not use its parameter classpath. When Maven runs your program, java.class.path holds Maven's own classpath: your server would not start, and the client would wait for a minute. Put the parameter classpath after -cp.",
                            "java -cp <the parameter classpath> com.setu.RailMcpServer", "java with another classpath");
                    return;
                }
                if (!"sahyadri-rail".equals(client.key())) {
                    R.fail("own_server_client", "The client is connected to your server, but it has another key. Give the key to the client's builder.", "sahyadri-rail", client.key());
                    return;
                }
            }
            R.pass("own_server_client", "Client and server, both yours: the same protocol Claude Desktop, IDEs and agents use.");
        });
    }
}
