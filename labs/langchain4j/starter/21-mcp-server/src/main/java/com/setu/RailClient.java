package com.setu;

import java.util.List;

import dev.langchain4j.mcp.client.DefaultMcpClient;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.mcp.client.transport.McpTransport;
import dev.langchain4j.mcp.client.transport.stdio.StdioMcpTransport;

/** Connects to your own server, exactly as chapter 20 connected to someone else's. */
public final class RailClient {

    private RailClient() {
    }

    // TODO (task own_server_client): start your own server as a child process and connect to it, as in chapter 20.
    //   The program is java; tell it where the classes are (-cp and the classpath) and which class to run.
    //   The client's key is "sahyadri-rail".
    public static McpClient connect(String classpath) {
        return null;
    }
}
