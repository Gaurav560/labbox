package com.opsdesk.check;

import java.time.Duration;
import java.util.List;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 3: tools a model can choose, read as a client reads them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch03Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        StringBuilder b = new StringBuilder();
        for (var c : r.content()) if (c instanceof McpSchema.TextContent t) b.append(t.text()).append('\n');
        return b.toString().strip();
    }

    @SuppressWarnings("unchecked")
    static Map<String, Object> prop(McpSchema.Tool t, String name) {
        var props = (Map<String, Object>) ((Map<String, Object>) t.inputSchema()).get("properties");
        return props == null ? null : (Map<String, Object>) props.get(name);
    }

    @SuppressWarnings("unchecked")
    static List<String> required(McpSchema.Tool t) {
        var r = ((Map<String, Object>) t.inputSchema()).get("required");
        return r == null ? List.of() : (List<String>) r;
    }

    @Test
    void toolParams() {
        R.task("tool_params", () -> {
            try (McpSyncClient c = client()) {
                var tool = c.listTools().tools().stream().filter(t -> t.name().equals("search_incidents")).findFirst().orElse(null);
                if (tool == null) {
                    R.fail("tool_params", "search_incidents is missing.");
                    return;
                }
                var service = prop(tool, "service");
                if (service == null || !List.of("CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT").equals(service.get("enum"))) {
                    R.fail("tool_params", "the service parameter should be a closed list: take a Service (the enum in Service.java) "
                            + "instead of a String.", "enum [CHECKOUT, PAYMENTS_API, NOTIFICATIONS, SEARCH, STOREFRONT]", String.valueOf(service));
                    return;
                }
                if (!(service.get("description") instanceof String d) || d.isBlank()) {
                    R.fail("tool_params", "describe the service parameter with @McpToolParam(description = ...).");
                    return;
                }
                var min = prop(tool, "minSeverity");
                if (min == null || !List.of("SEV1", "SEV2", "SEV3", "SEV4").equals(min.get("enum"))) {
                    R.fail("tool_params", "add a parameter Severity minSeverity.", "minSeverity, enum [SEV1, SEV2, SEV3, SEV4]", String.valueOf(min));
                    return;
                }
                if (!(min.get("description") instanceof String md) || md.isBlank()) {
                    R.fail("tool_params", "describe minSeverity too, so a model knows SEV1 is the worst.");
                    return;
                }
                if (required(tool).contains("minSeverity")) {
                    R.fail("tool_params", "minSeverity should be optional: @McpToolParam(..., required = false).");
                    return;
                }
                String all = text(c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "CHECKOUT"))));
                String bad = text(c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "CHECKOUT", "minSeverity", "SEV2"))));
                String pay = text(c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "PAYMENTS_API"))));
                if (!all.contains("INC-2041") || !all.contains("INC-2043")) {
                    R.fail("tool_params", "without minSeverity, checkout should still show both its open incidents.", "INC-2041 and INC-2043", all);
                    return;
                }
                if (!bad.contains("INC-2041") || bad.contains("INC-2043")) {
                    R.fail("tool_params", "with minSeverity SEV2, show only incidents at SEV2 or worse (INC-2043 is SEV3).", "INC-2041 only", bad);
                    return;
                }
                if (!pay.contains("INC-2038")) {
                    R.fail("tool_params", "PAYMENTS_API should find payments-api's incident: use service.id() to look it up.", "INC-2038", pay);
                    return;
                }
                var invented = c.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "payments")));
                R.pass("tool_params", "The schema now lists the five services and four severities, so a model picks from them instead of "
                        + "guessing. Spring AI even refuses an invented value: \"payments\" came back as "
                        + (Boolean.TRUE.equals(invented.isError()) ? "a tool error" : "an answer") + ".");
            }
        });
    }

    @Test
    void toolNames() {
        R.task("tool_names", () -> {
            try (McpSyncClient c = client()) {
                var tools = c.listTools().tools();
                if (tools.stream().anyMatch(t -> t.name().equals("getData"))) {
                    R.fail("tool_names", "the vague tool getData is still offered. Rename it get_incident.");
                    return;
                }
                var get = tools.stream().filter(t -> t.name().equals("get_incident")).findFirst().orElse(null);
                if (get == null) {
                    R.fail("tool_names", "no tool named get_incident.", "get_incident", tools.stream().map(McpSchema.Tool::name).toList().toString());
                    return;
                }
                for (var t : tools) {
                    if (!t.name().matches("[a-z][a-z0-9_]{0,63}")) {
                        R.fail("tool_names", "tool names should be lowercase words joined by underscores, like get_incident.", "snake_case", t.name());
                        return;
                    }
                    if (t.title() == null || t.title().isBlank() || t.title().equals(t.name())) {
                        R.fail("tool_names", "give " + t.name() + " a title for people: @McpTool(title = \"...\"), different from its name.", "a title like \"Incident details\"", t.title());
                        return;
                    }
                }
                String d = get.description() == null ? "" : get.description();
                if (d.length() < 40 || !d.contains("INC-")) {
                    R.fail("tool_names", "get_incident's description should say what it returns and show the id format (like INC-2041), "
                            + "so a model knows what to pass.", "a description with an example id", d);
                    return;
                }
                var idParam = prop(get, "id");
                if (idParam == null) {
                    R.fail("tool_names", "name get_incident's parameter id (it was x), so the schema says what it is.");
                    return;
                }
                String resolved = text(c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2030"))));
                if (!resolved.contains("INC-2030") || !resolved.toLowerCase().contains("resolved")) {
                    R.fail("tool_names", "get_incident INC-2030 should describe that resolved incident.", "INC-2030 ... resolved", resolved);
                    return;
                }
                String none = text(c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-9999"))));
                if (none.isBlank() || none.equals("not found")) {
                    R.fail("tool_names", "for an id that does not exist, say which id was not found, in a sentence.", "No incident INC-9999.", none);
                    return;
                }
                R.pass("tool_names", "getData is gone. get_incident says what it returns, what id to pass and when to use it, and both "
                        + "tools have titles for people and names for models.");
            }
        });
    }
}
