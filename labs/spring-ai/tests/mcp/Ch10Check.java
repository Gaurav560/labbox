package com.atlas.check;

import java.time.Duration;
import java.util.Map;
import java.util.stream.Collectors;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.core.env.Environment;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 10: Atlas as an MCP server, tested with a real MCP client. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch10Check {
    static final FakeOpenAi AI = new FakeOpenAi();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @LocalServerPort
    int port;

    @Autowired
    Environment env;

    String protocol() {
        return env.getProperty("spring.ai.mcp.server.protocol", "");
    }

    /** Why the handshake at /mcp did not work, in words that name the setting. Spring AI itself reports none of this. */
    String whyNoServer() {
        String p = protocol();
        if (p.isBlank()) return "no MCP server answered at /mcp. application.properties does not choose a protocol yet, and without one Spring AI starts its old SSE server at another address. Set spring.ai.mcp.server.protocol.";
        if (p.equalsIgnoreCase("MODERN")) return "your server speaks the newest generation of MCP, which has no handshake. The clients of this task begin with the handshake, so choose STREAMABLE.";
        if (p.equalsIgnoreCase("STREAMABLE")) return "the protocol is right, but the server did not answer the handshake at /mcp. Leave the endpoint and the other spring.ai.mcp.server settings as they are.";
        if (p.strip().equalsIgnoreCase("STREAMABLE")) return "there is a space after STREAMABLE. In a .properties file that space belongs to the value, so Spring AI does not know it. Delete the space.";
        return "no MCP server answered at /mcp. Spring AI does not know the protocol \"" + p + "\", and it starts without any error. Check the spelling.";
    }

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        return McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
    }

    @Test
    void mcpServer() {
        R.task("mcp_server", () -> {
            try (McpSyncClient c = client()) {
                McpSchema.InitializeResult init;
                try {
                    init = c.initialize();
                } catch (Exception e) {
                    R.fail("mcp_server", whyNoServer(), "spring.ai.mcp.server.protocol=STREAMABLE", protocol().isBlank() ? "no protocol set" : "spring.ai.mcp.server.protocol=" + protocol());
                    return;
                }
                if (protocol().equalsIgnoreCase("STATELESS")) {
                    R.fail("mcp_server", "a server answered, but one without sessions. The next step of this chapter works with a session id, so choose STREAMABLE. (Of two lines with the same name, the last one counts.)", "spring.ai.mcp.server.protocol=STREAMABLE", "spring.ai.mcp.server.protocol=STATELESS");
                    return;
                }
                String name = init.serverInfo().name();
                if (!"atlas-museum".equals(name)) {
                    boolean marks = name != null && name.replaceAll("[\\s\"']", "").equals("atlas-museum");
                    R.fail("mcp_server", marks ? "the name is nearly right, but it has a space or quotes around it. In a .properties file everything behind the = belongs to the value: only the name may stand there."
                            : "an MCP server answered, but with another name. Set spring.ai.mcp.server.name.", "\"atlas-museum\"", "\"" + name + "\"");
                    return;
                }
                if (init.instructions() == null || init.instructions().isBlank()) {
                    R.fail("mcp_server", "protocol and name are right. One line is missing: spring.ai.mcp.server.instructions, one sentence of yours that tells clients what this server is for.", "a sentence", "no instructions");
                    return;
                }
                String sentence = init.instructions().strip();
                // The sentence is the learner's own. It has to name something of this museum, in whatever words; one word alone is no sentence.
                boolean ours = java.util.regex.Pattern.compile("museum|planetar|exhibit|opening|\\bhours\\b|\\btimings?\\b|\\bshows?\\b|\\bvisit|\\bseats?\\b|deccan|\\bpune\\b|[\\u0900-\\u0DFF]{2}", java.util.regex.Pattern.CASE_INSENSITIVE).matcher(sentence).find();
                // What is left when the words are gone that every server could say of itself ("My first MCP server with some useful tools").
                String left = sentence.toLowerCase().replaceAll("\\b(this|is|it|an?|the|my|our|your|own|first|new|mcp|server|spring|ai|java|atlas|version|made|with|for|of|from|in|and|some|useful|tools?|hello|world|works?|todo|test\\w*|write|one|sentence|words?|here|go|instructions?|everybody)\\b|[\\W\\d_]+", " ").strip();
                boolean unsure = !ours && left.split(" +").length > 2 && !left.matches(".*\\b(weather|rain|wind|temperature)\\b.*");
                if (sentence.startsWith("Rain, wind and temperature") || !ours && !unsure || sentence.split("\\s+").length < 2) {
                    R.fail("mcp_server", sentence.startsWith("Rain") ? "the instructions are still those of the weather station. Tell clients in your own words what they can ask the museum's server."
                            : "the instructions do not say yet what can be asked here. Another assistant reads them to decide whether to ask your server: write one sentence that says what it can find out about the museum.", "a sentence of yours about the museum", sentence);
                    return;
                }
                R.pass("mcp_server", "A real MCP client connected to /mcp and met atlas-museum: Atlas now speaks the protocol."
                        + (unsure ? " One thing to look at: Check did not find the museum in your sentence. Another assistant has never heard of Atlas, so it needs to read what it can ask here: about the museum, its hours, its shows." : ""));
            }
        });
    }

    @Test
    void mcpTools() {
        R.task("mcp_tools", () -> {
            try (McpSyncClient c = client()) {
                try {
                    c.initialize();
                } catch (Exception e) {
                    R.fail("mcp_tools", "no MCP server answered at /mcp yet: do the mcp_server task first.");
                    return;
                }
                var names = c.listTools().tools().stream().map(McpSchema.Tool::name).collect(Collectors.toList());
                if (!names.contains("openingHours") || !names.contains("planetariumShows")) {
                    R.fail("mcp_tools", "the server lists no museum tools yet. McpConfig needs a method that returns a ToolCallbackProvider with the MuseumTools, and @Bean above it, or Spring never calls it.", "openingHours, planetariumShows, ...", names.toString());
                    return;
                }
                var missing = java.util.stream.Stream.of("today", "nextDay").filter(n -> !names.contains(n)).toList();
                if (!missing.isEmpty()) {
                    R.fail("mcp_tools", "the server offers only a part of the museum's tools. A client that hears \"next Saturday\" needs the date from them too: offer every @Tool method of MuseumTools.", "today, nextDay, openingHours, planetariumShows", names.toString());
                    return;
                }
                McpSchema.CallToolResult r = c.callTool(new McpSchema.CallToolRequest("openingHours", Map.of("date", "2026-11-30")));
                String text = r.content().stream().filter(x -> x instanceof McpSchema.TextContent).map(x -> ((McpSchema.TextContent) x).text()).collect(Collectors.joining(" "));
                if (!text.toLowerCase().contains("closed")) {
                    R.fail("mcp_tools", "the client called openingHours for a Monday, but the answer did not say closed.", "Closed on 2026-11-30 ...", text);
                    return;
                }
                McpSchema.CallToolResult s = c.callTool(new McpSchema.CallToolRequest("planetariumShows", Map.of("date", "2026-11-28")));
                String shows = s.content().stream().filter(x -> x instanceof McpSchema.TextContent).map(x -> ((McpSchema.TextContent) x).text()).collect(Collectors.joining(" "));
                if (!shows.contains("Black Holes")) {
                    R.fail("mcp_tools", "openingHours works, but planetariumShows gave no shows. The MuseumTools object needs its schedule: take the one that Spring hands to your method as a parameter.", "11:00 ..., 14:00 ..., 16:00 Black Holes", shows);
                    return;
                }
                R.pass("mcp_tools", "An MCP client listed " + names.size() + " tools and called two of them: any MCP-aware assistant can now use the museum's facts.");
            }
        });
    }
}
