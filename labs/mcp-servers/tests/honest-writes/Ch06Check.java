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

/** Chapter 4: writes, honestly labelled: annotations read as a client reads them, and the behaviour behind them. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch06Check {

    @LocalServerPort
    int port;

    @org.springframework.beans.factory.annotation.Autowired
    org.springframework.context.ApplicationContext context;

    /** The deploy log (DeployStore.log()), or null when there is no such bean. */
    List<?> deployLog() {
        try {
            Object store = context.getBean("deployStore");
            return (List<?>) store.getClass().getMethod("log").invoke(store);
        } catch (Exception e) {
            return null;
        }
    }

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(20)).build();
        c.initialize();
        return c;
    }

    static String text(McpSchema.CallToolResult r) {
        StringBuilder b = new StringBuilder();
        for (var c : r.content()) if (c instanceof McpSchema.TextContent t) b.append(t.text()).append('\n');
        return b.toString().strip();
    }

    static McpSchema.Tool tool(McpSyncClient c, String name) {
        return c.listTools().tools().stream().filter(t -> t.name().equals(name)).findFirst().orElse(null);
    }

    /** The names of the tool's parameters when they are not the wanted ones, or null when they are. */
    static String otherParameters(McpSchema.Tool t, String... wanted) {
        Object props = t.inputSchema() == null ? null : t.inputSchema().get("properties");
        var names = props instanceof Map<?, ?> m ? m.keySet().stream().map(String::valueOf).sorted().toList() : List.<String>of();
        return names.equals(java.util.Arrays.stream(wanted).sorted().toList()) ? null : names.isEmpty() ? "no parameter" : String.join(", ", names);
    }

    static String hints(McpSchema.Tool t) {
        var a = t.annotations();
        return a == null ? "(none)" : "readOnly=" + a.readOnlyHint() + ", destructive=" + a.destructiveHint()
                + ", idempotent=" + a.idempotentHint() + ", openWorld=" + a.openWorldHint();
    }

    McpSchema.CallToolResult call(McpSyncClient c, String name, Map<String, Object> args) {
        return c.callTool(new McpSchema.CallToolRequest(name, args));
    }

    @Test
    void idempotentAck() {
        R.task("idempotent_ack", () -> {
            try (McpSyncClient c = client()) {
                for (String name : List.of("search_incidents", "get_incident", "service_status", "incidents_between")) {
                    var t = tool(c, name);
                    if (t == null || t.annotations() == null || !Boolean.TRUE.equals(t.annotations().readOnlyHint())
                            || !Boolean.FALSE.equals(t.annotations().openWorldHint()) || !Boolean.FALSE.equals(t.annotations().destructiveHint())) {
                        R.fail("idempotent_ack", name + " only reads Opsdesk's own data and destroys nothing, but its annotations do not say so. Set the hints with "
                                + "annotations = @McpTool.McpAnnotations(...) on its @McpTool. A hint that you leave out keeps its cautious default.",
                                "readOnly=true, destructive=false, openWorld=false", t == null ? "(no tool)" : hints(t));
                        return;
                    }
                }
                var ack = tool(c, "acknowledge_incident");
                if (ack == null) {
                    R.fail("idempotent_ack", "the read tools are labelled; now add the tool acknowledge_incident.");
                    return;
                }
                String parameters = otherParameters(ack, "id", "engineer");
                if (parameters != null) {
                    R.fail("idempotent_ack", "acknowledge_incident takes an id and an engineer, under exactly these names: Spring AI shows a client the names of the Java parameters.",
                            "engineer, id", parameters);
                    return;
                }
                var a = ack.annotations();
                if (a == null || !Boolean.FALSE.equals(a.readOnlyHint()) || !Boolean.FALSE.equals(a.destructiveHint())
                        || !Boolean.TRUE.equals(a.idempotentHint()) || !Boolean.FALSE.equals(a.openWorldHint())) {
                    R.fail("idempotent_ack", "acknowledge_incident changes data, destroys nothing, can be repeated safely and stays inside Opsdesk.",
                            "readOnly=false, destructive=false, idempotent=true, openWorld=false", hints(ack));
                    return;
                }
                var first = call(c, "acknowledge_incident", Map.of("id", "INC-2041", "engineer", "meera"));
                var again = call(c, "acknowledge_incident", Map.of("id", "INC-2041", "engineer", "meera"));
                var kabir = call(c, "acknowledge_incident", Map.of("id", "INC-2041", "engineer", "kabir"));
                String after = text(call(c, "acknowledge_incident", Map.of("id", "INC-2041", "engineer", "ravi")));
                String detail = text(call(c, "get_incident", Map.of("id", "INC-2041")));
                if (Boolean.TRUE.equals(first.isError()) || !detail.toLowerCase().contains("acknowledged")) {
                    R.fail("idempotent_ack", "acknowledging INC-2041 should mark it ACKNOWLEDGED (store.acknowledge).", "acknowledged", detail);
                    return;
                }
                if (Boolean.TRUE.equals(again.isError()) || !text(again).contains("meera")) {
                    R.fail("idempotent_ack", "Meera's call was sent a second time, with the same arguments, as a client does after a lost answer. That must be a "
                            + "success that changes nothing and says who has the incident: it is what the label idempotent promises.",
                            "a success, already acknowledged by meera", (Boolean.TRUE.equals(again.isError()) ? "an error: " : "") + text(again));
                    return;
                }
                if (Boolean.TRUE.equals(kabir.isError()) || !text(kabir).contains("meera") || text(kabir).contains("acknowledged by kabir") && Words.takenBy(text(kabir), "kabir") || !after.contains("meera")) {
                    R.fail("idempotent_ack", "INC-2041 is Meera's. When Kabir asks for it, nothing may change, and the answer is a success that says who has it: in "
                            + "Opsdesk, whoever comes first keeps the incident.", "already acknowledged by meera", text(kabir) + (after.contains("meera") ? "" : " | the next call: " + after));
                    return;
                }
                var growth = call(c, "acknowledge_incident", Map.of("id", "INC-2043", "engineer", "kabir"));
                if (Boolean.TRUE.equals(growth.isError()) || !text(growth).toLowerCase().contains("growth") || Words.takenBy(text(growth), "kabir")) {
                    R.fail("idempotent_ack", "INC-2043 was acknowledged before Opsdesk kept names, so acknowledgedBy is empty for it, but its status is "
                            + "ACKNOWLEDGED. Nothing may change: answer that its own team, the growth team, already has it.",
                            "already acknowledged by the growth team", text(growth));
                    return;
                }
                var resolved = call(c, "acknowledge_incident", Map.of("id", "INC-2030", "engineer", "meera"));
                var unknown = call(c, "acknowledge_incident", Map.of("id", "INC-2042", "engineer", "meera"));
                if (!Boolean.TRUE.equals(resolved.isError()) || !Boolean.TRUE.equals(unknown.isError())) {
                    R.fail("idempotent_ack", "acknowledging a resolved incident (INC-2030) or an unknown one (INC-2042) should be a tool error.",
                            "two errors", text(resolved) + " | " + text(unknown));
                    return;
                }
                if (!text(unknown).matches("(?s).*INC-204[134].*")) {
                    R.fail("idempotent_ack", "INC-2042 does not exist, and the error says so, but it does not name the closest ids. With them, the assistant can "
                            + "correct a typing mistake on its own, as in chapter 3.", "an error naming INC-2041 and other close ids", text(unknown));
                    return;
                }
                R.pass("idempotent_ack", "The read tools say they only read, and acknowledge_incident says, truthfully, that it writes but can be "
                        + "repeated: the same call again changed nothing. And Kabir could not take the incident from Meera.");
            }
        });
    }

    @Test
    void destructiveRollback() {
        R.task("destructive_rollback", () -> {
            try (McpSyncClient c = client()) {
                var rb = tool(c, "rollback_deploy");
                if (rb == null) {
                    R.fail("destructive_rollback", "no tool named rollback_deploy yet.");
                    return;
                }
                String parameters = otherParameters(rb, "service", "reason");
                if (parameters != null) {
                    R.fail("destructive_rollback", "rollback_deploy takes a service and a reason, under exactly these names: Spring AI shows a client the names of the Java parameters.",
                            "reason, service", parameters);
                    return;
                }
                var a = rb.annotations();
                if (a == null || !Boolean.FALSE.equals(a.readOnlyHint()) || !Boolean.TRUE.equals(a.destructiveHint())
                        || !Boolean.FALSE.equals(a.idempotentHint()) || !Boolean.FALSE.equals(a.openWorldHint())) {
                    R.fail("destructive_rollback", "a rollback changes production and each call goes back one more version: destructive, and not "
                            + "idempotent. It stays inside Kaveri Cloud's systems.", "readOnly=false, destructive=true, idempotent=false, openWorld=false", hints(rb));
                    return;
                }
                String description = String.valueOf(rb.description());
                String wish = Words.repeats(description);
                if (wish == null) {
                    R.fail("destructive_rollback", "a model reads the description before it calls the tool, and it cannot learn from yours what a repeated call does: each call goes back one more version. "
                            + "Say that in words of your own.", "a description that says it", description);
                    return;
                }
                for (String reason : List.of("", "   ")) {
                    var noReason = call(c, "rollback_deploy", Map.of("service", "CHECKOUT", "reason", reason));
                    if (!Boolean.TRUE.equals(noReason.isError())) {
                        R.fail("destructive_rollback", "Check sent " + (reason.isEmpty() ? "an empty reason (\"\")" : "a reason of only spaces (\"   \")") + ", and got a normal "
                                + "result. Without a reason nothing may be rolled back, and the answer is a tool error (Results.error): the reason goes in the deploy log.", "an error", text(noReason));
                        return;
                    }
                }
                String one = text(call(c, "rollback_deploy", Map.of("service", "CHECKOUT", "reason", "INC-2041 card timeouts")));
                String two = text(call(c, "rollback_deploy", Map.of("service", "CHECKOUT", "reason", "still failing")));
                if (!one.contains("v413") || !one.contains("v412") || !two.contains("v412") || !two.contains("v411")) {
                    R.fail("destructive_rollback", "each call should roll checkout back one version and say from what to what." + (one.contains("v413") ? "" :
                            " The first call did not start at v413. Either the current version was read after the rollback, or the two calls without a reason, which got an error, rolled back all the same."),
                            "v413 to v412, then v412 to v411", one + " | " + two);
                    return;
                }
                var log = deployLog();
                if (log != null && (log.size() < 2 || !log.toString().contains("INC-2041 card timeouts") || !log.toString().contains("still failing"))) {
                    R.fail("destructive_rollback", "checkout went back, but the reason is not in the deploy log. It is asked for only for that: pass it on to deploys.rollBack.",
                            "... (INC-2041 card timeouts)", log.toString());
                    return;
                }
                var only = call(c, "rollback_deploy", Map.of("service", "NOTIFICATIONS", "reason", "test"));
                if (!Boolean.TRUE.equals(only.isError()) || !text(only).contains("v20")) {
                    R.fail("destructive_rollback", "notifications has only one version (v20): there is nothing to roll back to, which is an error.",
                            "an error naming v20", text(only));
                    return;
                }
                R.pass("destructive_rollback", "rollback_deploy is labelled destructive and not idempotent, and it behaves that way: two calls "
                        + "took checkout from v413 to v412 to v411. A careful client will ask before calling it." + wish);
            }
        });
    }
}
