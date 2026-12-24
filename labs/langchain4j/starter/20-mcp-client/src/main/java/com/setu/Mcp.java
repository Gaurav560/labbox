package com.setu;

import java.nio.file.Path;
import java.util.List;

import dev.langchain4j.mcp.McpToolProvider;
import dev.langchain4j.mcp.client.DefaultMcpClient;
import dev.langchain4j.mcp.client.McpClient;
import dev.langchain4j.mcp.client.transport.McpTransport;
import dev.langchain4j.mcp.client.transport.stdio.StdioMcpTransport;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.service.AiServices;

/** Setu reads the railway's notices through an MCP server it did not write. */
public final class Mcp {

    private Mcp() {
    }

    // TODO (task mcp_client): start the filesystem server as a child process and connect to it. The program is
    //   mcp-server-filesystem, and its one argument is the folder it may use. The client's key is "notices".
    //   You need two objects: a transport that starts the program, and a client that talks through it.
    public static McpClient filesystem(Path folder) {
        return null;
    }

    /** Every tool the server offers (18 of them, including write_file and delete_file) becomes Setu's tool. */
    public static Assistant assistantWithAllTools(ChatModel model, McpClient client) {
        return AiServices.builder(Assistant.class)
                .chatModel(model)
                .toolProvider(McpToolProvider.builder().mcpClients(client).build())
                .build();
    }

    // TODO (task mcp_tool_provider): this Assistant has no tools at all. Give it the server's tools, but only the two it
    //   needs to read notices: list_directory and read_text_file. assistantWithAllTools above shows how it gets
    //   all of them.
    public static Assistant assistant(ChatModel model, McpClient client) {
        return AiServices.create(Assistant.class, model);
    }
}
