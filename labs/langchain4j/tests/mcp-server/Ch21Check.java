package com.setu.check;

import java.time.Duration;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.setu.RailClient;

import dev.langchain4j.agent.tool.ToolExecutionRequest;
import dev.langchain4j.mcp.client.DefaultMcpClient;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.mcp.client.transport.stdio.StdioMcpTransport;

class Ch21Check {

    static final String CP = System.getProperty("java.class.path");

    /** The server's answer to a client's first message, without spaces: it holds the server's name and version. */
    static String hello() throws Exception {
        Process server = new ProcessBuilder("java", "-cp", CP, "com.setu.RailMcpServer").redirectError(ProcessBuilder.Redirect.DISCARD).start();
        try {
            var in = server.outputWriter();
            in.write("{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\",\"params\":{\"protocolVersion\":\"2025-06-18\",\"capabilities\":{},\"clientInfo\":{\"name\":\"check\",\"version\":\"1\"}}}\n");
            in.flush();
            var out = server.inputReader();
            String line = java.util.concurrent.CompletableFuture.supplyAsync(() -> out.lines().findFirst().orElse("")).get(20, java.util.concurrent.TimeUnit.SECONDS);
            return line.replace(" ", "");
        } finally {
            server.destroyForcibly();
        }
    }

    @Test
    void mcpServer() {
        R.task("mcp_server", () -> {
            McpClient client;
            try {
                client = DefaultMcpClient.builder().key("check")
                        .initializationTimeout(Duration.ofSeconds(20))
                        .transport(StdioMcpTransport.builder().command(List.of("java", "-cp", CP, "com.setu.RailMcpServer")).build())
                        .build();
            } catch (RuntimeException e) {
                R.fail("mcp_server", "Started RailMcpServer, but it never answered as an MCP server. Its main must make an McpServer with RailTools, connect it to standard input and output, and then keep running. It must print nothing else on standard output: that line would break the protocol.");
                return;
            }
            try (client) {
                List<String> names = client.listTools().stream().map(t -> t.name()).toList();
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
            String hello = hello();
            if (!hello.contains("\"name\":\"sahyadri-rail\"") || !hello.contains("\"version\":\"1.0.0\"")) {
                int at = hello.indexOf("\"serverInfo\"");
                R.fail("mcp_server", "The server works and offers its tools, but it introduces itself with another name or version. Put them in the McpImplementation that you give to the server.",
                        "\"serverInfo\":{\"name\":\"sahyadri-rail\",\"version\":\"1.0.0\"}", at < 0 ? "no serverInfo" : hello.substring(at, Math.min(hello.length(), at + 90)));
                return;
            }
            R.pass("mcp_server", "Your Java tools, served over MCP: any MCP client can now ask Sahyadri Rail for fares and dates.");
        });
    }

    @Test
    void ownServerClient() {
        R.task("own_server_client", () -> {
            McpClient client;
            try {
                client = RailClient.connect(CP);
            } catch (RuntimeException e) {
                String why = R.shortError(e);
                R.fail("own_server_client", "RailClient.connect started a program, but no MCP server answered. If the first task is not finished, finish your server first. Then look at the command: java, -cp, the classpath and com.setu.RailMcpServer, each as its own element.",
                        "a connected client", why.length() > 160 ? why.substring(0, 160) + "..." : why);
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
                if (!names.contains("fare")) {
                    R.fail("own_server_client", "Connected, but the tools are " + names + ".", "[fare, nextDate]", names.toString());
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
