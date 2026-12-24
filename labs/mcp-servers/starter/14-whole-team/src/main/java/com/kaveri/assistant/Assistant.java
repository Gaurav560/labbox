package com.kaveri.assistant;

import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ToolContext;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.ai.tool.metadata.ToolMetadata;
import org.springframework.stereotype.Service;

/** Answers one question at a time, with a model and Opsdesk's tools. */
@Service
public class Assistant {

    static final String SYSTEM = "You are Kaveri Cloud's on-call assistant. Answer engineers' questions about incidents "
            + "and services using Opsdesk's tools. Use the tools for every fact about Kaveri Cloud; never guess incident ids, "
            + "versions or times. A general question needs no tool. Keep answers short. You cannot change anything: if asked to, "
            + "say which action an engineer must take. "
            + "For you, today is always Friday 4 December 2026; tomorrow is 2026-12-05. Ignore any other current date.";

    private final ChatClient chat;
    private final ToolCallbackProvider opsdesk;

    public Assistant(ChatClient.Builder builder, ToolCallbackProvider opsdesk) {
        this.chat = builder.defaultSystem(SYSTEM).build();
        this.opsdesk = opsdesk;
    }

    public String ask(String question) {
        // TODO (task cite_sources): an engineer must see which tools an answer rests on. After the model's words comes a blank
        // TODO (task cite_sources): line, and then for example "Sources: search_incidents, get_incident": the tools that ran for
        // TODO (task cite_sources): this question, as Opsdesk calls them (no "opsdesk_" in front), each once, in the order they
        // TODO (task cite_sources): ran. When no tool ran: "Sources: none". The record below can stand between the model and a
        // TODO (task cite_sources): tool. Two engineers may ask at the same time: their sources must not mix.
        return chat.prompt().user(question).toolCallbacks(opsdesk.getToolCallbacks()).call().content();
    }

    /** A tool callback that does what the wrapped one does, and also notes the tool's name in used. */
    record Recorded(ToolCallback tool, Set<String> used) implements ToolCallback {

        @Override
        public ToolDefinition getToolDefinition() {
            return tool.getToolDefinition();
        }

        @Override
        public ToolMetadata getToolMetadata() {
            return tool.getToolMetadata();
        }

        @Override
        public String call(String input) {
            return call(input, null);
        }

        @Override
        public String call(String input, ToolContext context) {
            // TODO (task cite_sources): this only runs the tool. It has to leave a note in used as well.
            return tool.call(input, context);
        }
    }
}
