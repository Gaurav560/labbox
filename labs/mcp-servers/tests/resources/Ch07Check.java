package com.opsdesk.check;

import java.time.Duration;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpError;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 7: resources, listed and read as a client does; links followed. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch07Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        c.initialize();
        return c;
    }

    static String read(McpSyncClient c, String uri) {
        var r = c.readResource(new McpSchema.ReadResourceRequest(uri));
        StringBuilder b = new StringBuilder();
        for (var x : r.contents()) if (x instanceof McpSchema.TextResourceContents t) b.append(t.text());
        return b.toString();
    }

    static String failure(McpSyncClient c, String uri) {
        try {
            read(c, uri);
            return null;
        } catch (McpError e) {
            return e.getJsonRpcError().message() + " " + e.getJsonRpcError().data();
        } catch (Exception e) {
            return String.valueOf(e.getMessage());
        }
    }

    @Test
    void runbooks() {
        R.task("runbooks", () -> {
            try (McpSyncClient c = client()) {
                var policy = c.listResources().resources().stream().filter(r -> r.uri().equals("opsdesk://oncall-policy")).findFirst().orElse(null);
                if (policy == null) {
                    R.fail("runbooks", "no resource at opsdesk://oncall-policy. Put @McpResource(uri = \"opsdesk://oncall-policy\", ...) on a method of OpsdeskResources.");
                    return;
                }
                if (!"text/markdown".equals(policy.mimeType()) || policy.description() == null || policy.description().isBlank()) {
                    R.fail("runbooks", "the policy resource needs mimeType \"text/markdown\" and a description, so a client knows what it is.",
                            "text/markdown, with a description", policy.mimeType() + ", " + policy.description());
                    return;
                }
                if (!read(c, "opsdesk://oncall-policy").contains("within 15 minutes")) {
                    R.fail("runbooks", "reading opsdesk://oncall-policy should return RunbookStore.ONCALL_POLICY.");
                    return;
                }
                var template = c.listResourceTemplates().resourceTemplates().stream()
                        .filter(t -> t.uriTemplate().equals("opsdesk://runbooks/{service}")).findFirst().orElse(null);
                if (template == null) {
                    R.fail("runbooks", "no resource template opsdesk://runbooks/{service}. A uri with {service} in it becomes a template, and "
                            + "the method gets the service as its parameter.");
                    return;
                }
                if (!read(c, "opsdesk://runbooks/payments-api").contains("Settlement batch stuck")) {
                    R.fail("runbooks", "opsdesk://runbooks/payments-api should return payments-api's runbook.");
                    return;
                }
                String miss = failure(c, "opsdesk://runbooks/search");
                if (miss == null) {
                    R.fail("runbooks", "search has no runbook: reading opsdesk://runbooks/search should fail, not return something.");
                    return;
                }
                if (!miss.contains("checkout") || !miss.contains("payments-api") || !miss.contains("storefront")) {
                    R.fail("runbooks", "when a runbook is missing, say so and list the services that have one, so the reader knows what to ask for.",
                            "a message listing checkout, payments-api, storefront", miss);
                    return;
                }
                R.pass("runbooks", "The on-call policy and every runbook are now resources: a client lists them, reads them, and for a "
                        + "missing runbook learns which ones exist.");
            }
        });
    }

    @Test
    void resourceLinks() {
        R.task("resource_links", () -> {
            try (McpSyncClient c = client()) {
                var r = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2041")));
                var link = r.content().stream().filter(x -> x instanceof McpSchema.ResourceLink).map(x -> (McpSchema.ResourceLink) x).findFirst().orElse(null);
                if (link == null) {
                    R.fail("resource_links", "get_incident INC-2041 (checkout) should add a resource link to checkout's runbook to its content.",
                            "a ResourceLink", r.content().stream().map(x -> x.getClass().getSimpleName()).toList().toString());
                    return;
                }
                if (!"opsdesk://runbooks/checkout".equals(link.uri()) || link.name() == null || link.name().isBlank()
                        || !"text/markdown".equals(link.mimeType())) {
                    R.fail("resource_links", "the link needs the runbook's uri, a name and the mimeType text/markdown.",
                            "opsdesk://runbooks/checkout, a name, text/markdown", link.uri() + ", " + link.name() + ", " + link.mimeType());
                    return;
                }
                if (r.content().stream().anyMatch(x -> x instanceof McpSchema.TextContent t && t.text().contains("Card timeouts only"))) {
                    R.fail("resource_links", "the runbook's text is pasted into the answer as well. Link to it; the client reads it only if it needs it.");
                    return;
                }
                if (!read(c, link.uri()).contains("checkout runbook")) {
                    R.fail("resource_links", "following the link should give checkout's runbook.");
                    return;
                }
                var noBook = c.callTool(new McpSchema.CallToolRequest("get_incident", Map.of("id", "INC-2044")));
                if (noBook.content().stream().anyMatch(x -> x instanceof McpSchema.ResourceLink)) {
                    R.fail("resource_links", "INC-2044 is a search incident, and search has no runbook: do not link to a page that does not exist.");
                    return;
                }
                R.pass("resource_links", "get_incident now answers with the incident and a link to its runbook. The model sees the link, and "
                        + "reads the runbook only when it needs it, instead of carrying it in every answer.");
            }
        });
    }
}
