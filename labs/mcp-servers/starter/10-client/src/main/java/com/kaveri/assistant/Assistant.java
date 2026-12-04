package com.kaveri.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.stereotype.Service;

/** Answers one question at a time, with a model and Opsdesk's tools. */
@Service
public class Assistant {

    static final String SYSTEM = "You are Kaveri Cloud's on-call assistant. Answer engineers' questions about incidents "
            + "and services using Opsdesk's tools. Use the tools for every fact; never guess incident ids, versions or "
            + "times. Keep answers short. You cannot change anything: if asked to, say which action an engineer must take.";

    private final ChatClient chat;

    public Assistant(ChatClient.Builder builder) {
        // TODO (task assistant_answer): give the model Opsdesk's tools and the SYSTEM prompt. Take a ToolCallbackProvider
        // TODO (task assistant_answer): (Spring AI makes one from the MCP connection) and use defaultSystem(SYSTEM) and
        // TODO (task assistant_answer): defaultToolCallbacks(...) on the builder.
        this.chat = builder.build();
    }

    public String ask(String question) {
        return chat.prompt().user(question).call().content();
    }
}
