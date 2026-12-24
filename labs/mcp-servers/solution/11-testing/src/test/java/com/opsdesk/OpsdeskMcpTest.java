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
import org.springframework.beans.factory.annotation.Autowired;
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

    @Test
    void writeToolsAreLabelledHonestly() {
        var tools = client.listTools().tools();
        var rollback = tools.stream().filter(t -> t.name().equals("rollback_deploy")).findFirst().orElseThrow();
        var search = tools.stream().filter(t -> t.name().equals("search_incidents")).findFirst().orElseThrow();

        assertThat(rollback.annotations().destructiveHint()).as("rollback_deploy is labelled destructive").isTrue();
        assertThat(rollback.annotations().readOnlyHint()).as("rollback_deploy is not labelled read-only").isFalse();
        assertThat(search.annotations().readOnlyHint()).as("search_incidents is labelled read-only").isTrue();
    }

    @Test
    void rollbackFromAClientThatCannotAskChangesNothing(@Autowired DeployStore deploys) {
        var r = client.callTool(new McpSchema.CallToolRequest("rollback_deploy",
                Map.of("service", "SEARCH", "reason", "a test")));

        assertThat(r.isError()).isTrue();
        assertThat(text(r)).contains("Nothing was changed");
        assertThat(deploys.current("search")).isEqualTo("v151");
    }

    @Test
    void runbookFileStaysInsideItsFolder() {
        var r = client.callTool(new McpSchema.CallToolRequest("runbook_file", Map.of("name", "../pom.xml")));

        assertThat(r.isError()).isTrue();
        assertThat(text(r)).doesNotContain("<project");
    }
}
