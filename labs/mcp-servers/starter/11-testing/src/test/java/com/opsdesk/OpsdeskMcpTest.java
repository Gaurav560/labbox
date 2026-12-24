package com.opsdesk;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.Map;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Opsdesk's contracts, checked the way a client sees them: over MCP, on a real port. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OpsdeskMcpTest {

    @LocalServerPort
    int port;

    McpSyncClient client;

    @BeforeEach
    void connect() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        client = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        client.initialize();
    }

    @AfterEach
    void disconnect() {
        client.close();
    }

    /** The text of a tool result, all text items joined. */
    static String text(McpSchema.CallToolResult r) {
        return r.content().stream().filter(c -> c instanceof McpSchema.TextContent)
                .map(c -> ((McpSchema.TextContent) c).text()).reduce("", String::concat);
    }

    @Test
    void searchFindsEveryOpenCheckoutIncident() {
        var r = client.callTool(new McpSchema.CallToolRequest("search_incidents", Map.of("service", "CHECKOUT")));

        assertThat(r.isError()).isFalse();
        assertThat(text(r)).contains("INC-2041", "INC-2043").doesNotContain("INC-2030");
    }

    // TODO (task own_tests): a test of the labels a client sees: rollback_deploy says that it changes production and can
    // TODO (task own_tests): do damage; search_incidents says that it only reads.

    // TODO (task own_tests): a test of the refused rollback: this client cannot ask an engineer anything, so rolling back
    // TODO (task own_tests): SEARCH is refused, and search still runs the version it ran before.

    // TODO (task own_tests): a test of the runbook folder: runbook_file refuses ../pom.xml, and nothing of that file comes back.
}
