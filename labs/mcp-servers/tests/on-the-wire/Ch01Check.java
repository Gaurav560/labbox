package com.opsdesk.check;

import java.time.Duration;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 1: Opsdesk on the wire, tested with a real MCP client. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch01Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        return McpClient.sync(transport).requestTimeout(Duration.ofSeconds(20)).build();
    }

    static String text(McpSchema.CallToolResult r) {
        StringBuilder b = new StringBuilder();
        for (var c : r.content()) {
            if (c instanceof McpSchema.TextContent t) b.append(t.text()).append('\n');
        }
        return b.toString();
    }

    /** What is wrong with one incident's line in the answer, or null when the line has everything the task asks for. */
    static String lineProblem(String answer, String id, String severity, String status, String title, String team, String time) {
        String line = answer.lines().filter(l -> l.contains(id)).findFirst().orElse("");
        if (answer.lines().anyMatch(l -> l.contains("INC-2041") && l.contains("INC-2043"))) {
            return "write one line per incident; here INC-2041 and INC-2043 stand on the same line.";
        }
        var missing = new java.util.ArrayList<String>();
        if (!line.contains(severity)) missing.add("its severity (" + severity + ")");
        if (!line.toLowerCase().contains(status)) missing.add("its status (" + status + ")");
        if (!line.contains(title)) missing.add("its title (" + title + ")");
        if (!line.toLowerCase().contains(team)) missing.add("its team (" + team + ")");
        if (!line.contains(time)) missing.add("when it was opened (" + time + ")");
        return missing.isEmpty() ? null : "the line for " + id + " leaves out " + String.join(", ", missing)
                + ". The model knows only what the answer says.";
    }

    @Test
    void serverOn() {
        R.task("server_on", () -> {
            try (McpSyncClient c = client()) {
                McpSchema.InitializeResult init;
                try {
                    init = c.initialize();
                } catch (Exception e) {
                    R.fail("server_on", "no MCP server answered at /mcp. Set spring.ai.mcp.server.protocol=STREAMABLE in application.properties: "
                            + "without it, Spring AI 2.1 serves the old SSE transport, which has no /mcp.");
                    return;
                }
                var info = init.serverInfo();
                if (!"opsdesk".equals(info.name())) {
                    R.fail("server_on", "an MCP server answered, but with another name. Set spring.ai.mcp.server.name.", "opsdesk", info.name());
                    return;
                }
                if (!"1.0.0".equals(info.version())) {
                    R.fail("server_on", "set spring.ai.mcp.server.version.", "1.0.0", info.version());
                    return;
                }
                // The value STATELESS opens /mcp too, but without the session that this chapter takes apart.
                var hello = java.net.http.HttpRequest.newBuilder(java.net.URI.create("http://127.0.0.1:" + port + "/mcp")).header("Content-Type", "application/json")
                        .header("Accept", "application/json, text/event-stream").POST(java.net.http.HttpRequest.BodyPublishers.ofString("{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"initialize\","
                                + "\"params\":{\"protocolVersion\":\"2025-11-25\",\"capabilities\":{},\"clientInfo\":{\"name\":\"check\",\"version\":\"1\"}}}")).build();
                var greeted = java.net.http.HttpClient.newHttpClient().send(hello, java.net.http.HttpResponse.BodyHandlers.ofString());
                if (greeted.headers().firstValue("Mcp-Session-Id").isEmpty()) {
                    R.fail("server_on", "Opsdesk answers at /mcp, but it starts no session: the answer to initialize has no header Mcp-Session-Id. That is another transport. "
                            + "Set spring.ai.mcp.server.protocol to STREAMABLE.", "a header Mcp-Session-Id", "no such header");
                    return;
                }
                String ins = init.instructions();
                if (ins == null || ins.isBlank() || !Words.aboutIncidents(ins)) {
                    R.fail("server_on", "give the server instructions that tell an assistant, in words of your own, what Opsdesk is for: the incidents of Kaveri Cloud's services. "
                            + "Set spring.ai.mcp.server.instructions.", "instructions about incidents", ins);
                    return;
                }
                if (ins.strip().split("\\s+").length < 3) {
                    R.fail("server_on", "the instructions are no sentence yet. A model reads them to learn what this server is for and when to use it: write one or two whole sentences.",
                            "one or two sentences", ins);
                    return;
                }
                R.pass("server_on", "A real MCP client connected to /mcp and met opsdesk 1.0.0, speaking protocol " + init.protocolVersion()
                        + ", with instructions it can show its model.");
            }
        });
    }

    @Test
    void firstTool() {
        R.task("first_tool", () -> {
            try (McpSyncClient c = client()) {
                try {
                    c.initialize();
                } catch (Exception e) {
                    R.fail("first_tool", "no MCP server answered at /mcp yet: switch the server on first (task server_on).");
                    return;
                }
                var tool = c.listTools().tools().stream().filter(t -> t.name().equals("search_incidents")).findFirst();
                if (tool.isEmpty()) {
                    R.fail("first_tool", "the server offers no tool named search_incidents. Annotate a method of IncidentTools with "
                            + "@McpTool(name = \"search_incidents\", description = \"...\").");
                    return;
                }
                if (tool.get().description() == null || tool.get().description().isBlank()) {
                    R.fail("first_tool", "search_incidents has no description. A model reads it to decide when to use the tool.");
                    return;
                }
                var schema = tool.get().inputSchema();
                var parameters = schema != null && schema.get("properties") instanceof Map<?, ?> p ? p.keySet().stream().map(String::valueOf).sorted().toList() : java.util.List.<String>of();
                var required = schema != null && schema.get("required") instanceof java.util.Collection<?> q ? q.stream().map(String::valueOf).sorted().toList() : java.util.List.<String>of();
                if (!parameters.contains("service")) {
                    R.fail("first_tool", "a client calls the tool with service=checkout, and your tool has no parameter called service. Spring AI takes the name of the method's parameter, so call "
                            + "it service.", "service", parameters.isEmpty() ? "no parameter" : String.join(", ", parameters));
                    return;
                }
                if (required.stream().anyMatch(n -> !n.equals("service"))) {
                    R.fail("first_tool", "the tool takes one parameter, service. Yours asks for more, so a call with the service alone is refused.", "service", String.join(", ", required));
                    return;
                }
                String checkout = text(c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "checkout"))));
                if (checkout.strip().matches("(?s)\\[\\s*[\"{].*") && checkout.contains("INC-2041")) {  // a JSON list, and not a line that begins with [SEV2]
                    R.fail("first_tool", "the incidents are there, but as JSON, all on one line: your method returns a list, and that is how Spring AI writes a list. Return one text, with the "
                            + "lines joined by line breaks.",
                            "one line per incident", checkout.strip());
                    return;
                }
                if (!checkout.contains("INC-2041") || !checkout.contains("INC-2043")) {
                    R.fail("first_tool", "for checkout, the answer should list its open incidents, INC-2041 and INC-2043.", "INC-2041 and INC-2043", checkout.strip());
                    return;
                }
                if (checkout.contains("INC-2038") || checkout.contains("INC-2036")) {
                    R.fail("first_tool", "for checkout, list only checkout's open incidents (not other services', not resolved ones).", "INC-2041 and INC-2043", checkout.strip());
                    return;
                }
                String problem = lineProblem(checkout, "INC-2041", "SEV2", "open", "Card payments time out for some shops", "payments", "09:12");
                if (problem == null) {
                    problem = lineProblem(checkout, "INC-2043", "SEV3", "acknowledged", "Coupon codes rejected on the mobile app", "growth", "10:40");
                }
                if (problem != null) {
                    R.fail("first_tool", problem, "one line per incident, each with id, severity, status, title, team and when it was opened", checkout.strip());
                    return;
                }
                if (checkout.indexOf("INC-2041") > checkout.indexOf("INC-2043")) {
                    R.fail("first_tool", "store.open(service) gives the incidents worst first, and your answer has another order. Keep theirs: the worst one is what an engineer must see first.",
                            "INC-2041 (SEV2), then INC-2043 (SEV3)", checkout.strip());
                    return;
                }
                var none = c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "notifications")));
                String quiet = text(none).strip().equals("null") ? "" : text(none);
                if (quiet.contains("INC-2041") || quiet.contains("INC-2043")) {
                    R.fail("first_tool", "for notifications, the answer lists checkout's incidents. Ask the store for the service that the client named: store.open(service).",
                            "no open incidents", quiet.strip());
                    return;
                }
                if (quiet.contains("INC-2030")) {
                    R.fail("first_tool", "notifications has only a resolved incident (INC-2030); an open-incident search should not show it.", "no open incidents", quiet.strip());
                    return;
                }
                if (quiet.isBlank()) {
                    R.fail("first_tool", "when a service has no open incidents, say so in a sentence; an empty answer leaves the model guessing.", "a sentence",
                            text(none).isBlank() ? "(nothing)" : text(none).strip());
                    return;
                }
                if (Boolean.TRUE.equals(none.isError())) {
                    R.fail("first_tool", "notifications has no open incidents. That is good news and a normal answer, but your tool ended with an exception, so the client gets an error. "
                            + "Return a sentence.", "a sentence", "an error: " + quiet.strip().lines().findFirst().orElse(""));
                    return;
                }
                R.pass("first_tool", "search_incidents is on the wire: any MCP client can list it, read its description and call it. "
                        + "For checkout it found INC-2041 and INC-2043, worst first.");
            }
        });
    }
}
