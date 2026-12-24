package com.kaveri.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.stereotype.Service;

/** Answers one question at a time, with a model and Opsdesk's tools. */
@Service
public class Assistant {

    static final String SYSTEM = "You are Kaveri Cloud's on-call assistant. Answer engineers' questions about incidents "
            + "and services using Opsdesk's tools. Use the tools for every fact; never guess incident ids, versions or "
            + "times. Keep answers short. You cannot change anything: if asked to, say which action an engineer must take. "
            + "For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date.";

    private final ChatClient chat;

    public Assistant(ChatClient.Builder builder) {
        // TODO (task assistant_answer): the model knows nothing yet. Give it, for every question, its rules (SYSTEM) and
        // TODO (task assistant_answer): Opsdesk's tools. The MCP client starter has put the tools, already filtered, into a
        // TODO (task assistant_answer): bean of type ToolCallbackProvider.
        this.chat = builder.build();
    }

    public String ask(String question) {
        return chat.prompt().user(question).call().content();
    }
}
