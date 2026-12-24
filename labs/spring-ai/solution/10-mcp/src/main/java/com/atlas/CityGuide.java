package com.atlas;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Plays the partner: the city tourism app, with an assistant of its own. It knows the museum only through MCP. */
@RestController
public class CityGuide {

    private final ChatClient chat;
    private final String museum;

    public CityGuide(ChatClient.Builder builder, @Value("${city.museum:http://localhost:8080}") String museum) {
        this.chat = builder.defaultSystem("""
                You are the city guide of Pune. Answer in at most three short sentences.
                Take every fact from your tools, and never invent one.
                """).build();
        this.museum = museum;
    }

    /** GET /city/ask?q=... The city guide's model answers, with its own tool and the museum's tools. */
    @GetMapping("/city/ask")
    public String ask(@RequestParam String q) {
        try (McpSyncClient client = connect()) {
            return chat.prompt()
                    .user(q)
                    .tools(new Buses(), new SyncMcpToolCallbackProvider(client))
                    .call()
                    .content();
        }
    }

    /** Connects to the museum's server at /mcp, and says hello ("initialize"). A real app would keep the connection open. */
    private McpSyncClient connect() {
        McpSyncClient client = McpClient.sync(HttpClientStreamableHttpTransport.builder(museum).build()).build();
        client.initialize();
        return client;
    }

    /** The city guide's own tool. The museum knows nothing about it. */
    static class Buses {

        @Tool(description = "Which city bus goes to a sight, and how often.")
        String busTo(@ToolParam(description = "the name of the sight") String sight) {
            System.out.println("  city guide: busTo(" + sight + ")");
            return "Bus 5 from Pune Station goes to " + sight + " every 15 minutes. The ride takes 25 minutes.";
        }
    }
}
