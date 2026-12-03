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

    // TODO (task own_tests): a test that the write tools are labelled honestly: in client.listTools(), rollback_deploy's
    // TODO (task own_tests): annotations say destructiveHint true and readOnlyHint false; search_incidents says readOnlyHint true.

    // TODO (task own_tests): a test that rollback_deploy, called by this client (it cannot elicit), returns isError and changes
    // TODO (task own_tests): nothing: search's version is still v151 afterwards (ask Opsdesk, or autowire DeployStore).

    // TODO (task own_tests): a test that runbook_file refuses "../pom.xml" with isError, and does not return the pom's text.
}
