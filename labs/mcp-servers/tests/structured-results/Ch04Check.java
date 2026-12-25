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

/** Chapter 2: structured results, read as a program reads them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch04Check {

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

    McpSchema.CallToolResult status(McpSyncClient c, String service) {
        return c.callTool(new McpSchema.CallToolRequest("service_status", Map.of("service", service)));
    }

    /** Does the advertised output schema say that worstSeverity may be null? */
    static boolean nullAllowed(McpSyncClient c) {
        return c.listTools().tools().stream().filter(t -> t.name().equals("service_status")).map(McpSchema.Tool::outputSchema)
                .anyMatch(s -> s instanceof Map<?, ?> m && m.get("properties") instanceof Map<?, ?> p
                        && String.valueOf(p.get("worstSeverity")).contains("null"));
    }

    @Test
    @SuppressWarnings("unchecked")
    void outputSchema() {
        R.task("output_schema", () -> {
            try (McpSyncClient c = client()) {
                var tool = c.listTools().tools().stream().filter(t -> t.name().equals("service_status")).findFirst().orElse(null);
                if (tool == null) {
                    R.fail("output_schema", "no tool named service_status yet.");
                    return;
                }
                if (tool.description() == null || tool.description().isBlank()) {
                    R.fail("output_schema", "service_status has no description. A model reads it to decide when to use the tool: say what the tool returns.");
                    return;
                }
                if (tool.title() == null || !tool.title().strip().equalsIgnoreCase("Service status")) {
                    R.fail("output_schema", "people see a tool's title in their assistant, and service_status has another one or none. Set title on its @McpTool.",
                            "Service status", tool.title() == null || tool.title().isBlank() ? "(no title)" : tool.title());
                    return;
                }
                if (tool.outputSchema() == null) {
                    R.fail("output_schema", "service_status advertises no output schema. That takes two things: generateOutputSchema = true on its @McpTool, and a method that returns a "
                            + "ServiceStatus. (For a String there is nothing to describe.)");
                    return;
                }
                var props = (Map<String, Object>) ((Map<String, Object>) tool.outputSchema()).get("properties");
                for (String f : List.of("service", "healthy", "openIncidents", "worstSeverity", "incidents")) {
                    if (props == null || !props.containsKey(f)) {
                        R.fail("output_schema", "the output schema should describe every field of ServiceStatus; " + f + " is missing. Return a ServiceStatus.",
                                "service, healthy, openIncidents, worstSeverity, incidents", props == null ? "(no properties)" : props.keySet().toString());
                        return;
                    }
                }
                if (!(tool.inputSchema().get("properties") instanceof Map<?, ?> in) || !in.containsKey("service")) {
                    R.fail("output_schema", "the argument of service_status should be named service. The name of the Java parameter is the name that every client writes.",
                            "{\"service\": \"CHECKOUT\"}", String.valueOf(tool.inputSchema().get("properties")));
                    return;
                }
                var r = status(c, "CHECKOUT");
                if (Boolean.TRUE.equals(r.isError()) || !(r.structuredContent() instanceof Map<?, ?> s)) {
                    R.fail("output_schema", "service_status CHECKOUT should return structured content.", "a ServiceStatus", text(r));
                    return;
                }
                var sc = (Map<String, Object>) s;
                var ids = ((List<Map<String, Object>>) sc.getOrDefault("incidents", List.of())).stream().map(m -> m.get("id")).toList();
                if (!"checkout".equals(sc.get("service"))) {
                    R.fail("output_schema", "the field service should hold the service's id, as in Opsdesk's data, not the name of the enum "
                            + "constant. Service.id() gives the id.", "checkout", String.valueOf(sc.get("service")));
                    return;
                }
                if (!Boolean.FALSE.equals(sc.get("healthy")) || !Integer.valueOf(2).equals(sc.get("openIncidents"))
                        || !"SEV2".equals(sc.get("worstSeverity")) || !ids.equals(List.of("INC-2041", "INC-2043"))) {
                    R.fail("output_schema", "for checkout: not healthy, 2 open, worst SEV2, and the incidents INC-2041 and INC-2043 in that order.",
                            "healthy=false, openIncidents=2, worstSeverity=SEV2, incidents=[INC-2041, INC-2043]", sc.toString());
                    return;
                }
                // A healthy service has null as its worst severity for now, so its result may still be an error here. But a resolved incident is never an open one.
                var done = status(c, "NOTIFICATIONS");
                if (done.structuredContent() instanceof Map<?, ?> n && !Integer.valueOf(0).equals(n.get("openIncidents"))) {
                    R.fail("output_schema", "checkout is right. But notifications has one incident, INC-2030, and that one is resolved; your tool counts it as open. store.open gives only the open ones.",
                            "0 open incidents for notifications", String.valueOf(n));
                    return;
                }
                if (!text(r).startsWith("{")) {
                    R.fail("output_schema", "the result should also carry the same data as JSON text, for clients that do not read structuredContent.");
                    return;
                }
                R.pass("output_schema", "service_status advertises its output schema and returns checkout's health as structured content, with the "
                        + "same JSON as text for older clients. A dashboard can read healthy, openIncidents and worstSeverity directly.");
            }
        });
    }

    @Test
    @SuppressWarnings("unchecked")
    void optionalFields() {
        R.task("optional_fields", () -> {
            try (McpSyncClient c = client()) {
                if (c.listTools().tools().stream().noneMatch(t -> t.name().equals("service_status"))) {
                    R.fail("optional_fields", "write service_status first (task output_schema).");
                    return;
                }
                var r = status(c, "NOTIFICATIONS");
                if (Boolean.TRUE.equals(r.isError()) && nullAllowed(c)) {
                    R.fail("optional_fields", "the schema allows null now, but your tool stopped with an exception for a healthy service. A usual reason: "
                            + "Optional.of(null) throws one. What min gives you is an Optional already, and it is empty when nothing is open.",
                            "a valid status", text(r).replace("null", "").isBlank() ? "an exception without a message" : text(r));
                    return;
                }
                if (Boolean.TRUE.equals(r.isError())) {
                    R.fail("optional_fields", "for a healthy service the result breaks its own output schema, so the client gets an error. "
                            + "Make worstSeverity able to be empty (Optional<Severity>), so the schema allows null.", "a valid status", text(r));
                    return;
                }
                var sc = (Map<String, Object>) r.structuredContent();
                if (sc == null) {
                    R.fail("optional_fields", "service_status returns no structured content yet: finish the first task (output_schema) first.");
                    return;
                }
                if (!Boolean.TRUE.equals(sc.get("healthy")) || !Integer.valueOf(0).equals(sc.get("openIncidents"))
                        || sc.get("worstSeverity") != null || !((List<?>) sc.getOrDefault("incidents", List.of("x"))).isEmpty()) {
                    R.fail("optional_fields", "for notifications (its only incident is resolved): healthy, 0 open, no worst severity, no incidents.",
                            "healthy=true, openIncidents=0, worstSeverity=null, incidents=[]", String.valueOf(sc));
                    return;
                }
                for (var want : Map.of("SEARCH", "SEV4", "PAYMENTS_API", "SEV1", "CHECKOUT", "SEV2").entrySet()) {
                    var x = (Map<String, Object>) status(c, want.getKey()).structuredContent();
                    if (x == null || !want.getValue().equals(x.get("worstSeverity"))) {
                        R.fail("optional_fields", "the worst severity should still be filled in when there are open incidents.",
                                want.getKey() + ": " + want.getValue(), String.valueOf(x));
                        return;
                    }
                }
                R.pass("optional_fields", "Healthy services now return a valid status too: the schema says worstSeverity may be null, and it is. "
                        + "Unhealthy ones still report their worst severity.");
            }
        });
    }
}
