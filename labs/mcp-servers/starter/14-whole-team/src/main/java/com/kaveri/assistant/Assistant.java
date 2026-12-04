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
            + "and services using Opsdesk's tools. Use the tools for every fact; never guess incident ids, versions or "
            + "times. Keep answers short. You cannot change anything: if asked to, say which action an engineer must take.";

    private final ChatClient chat;
    private final ToolCallbackProvider opsdesk;

    public Assistant(ChatClient.Builder builder, ToolCallbackProvider opsdesk) {
        this.chat = builder.defaultSystem(SYSTEM).build();
        this.opsdesk = opsdesk;
    }

    public String ask(String question) {
        // TODO (task cite_sources): an engineer must see what an answer rests on. Wrap each of opsdesk.getToolCallbacks() in
        // TODO (task cite_sources): a Recorded (below) that notes the tool's name in a Set when it runs, pass the wrapped
        // TODO (task cite_sources): callbacks with .toolCallbacks(...), and end the answer with a blank line and
        // TODO (task cite_sources): "Sources: search_incidents, get_incident" (names without the "opsdesk_" prefix, in the
        // TODO (task cite_sources): order used, each once), or "Sources: none" when no tool ran.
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
            // TODO (task cite_sources): note the name, then run the tool.
            return tool.call(input, context);
        }
    }
}
