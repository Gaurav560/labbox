package com.kaveri.assistant;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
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

    /** The model's answer, then the Opsdesk tools it rests on, so an engineer can check them. */
    public String ask(String question) {
        Set<String> used = new LinkedHashSet<>();
        List<ToolCallback> tools = new ArrayList<>();
        for (ToolCallback tool : opsdesk.getToolCallbacks()) {
            tools.add(new Recorded(tool, used));
        }
        String answer = chat.prompt().user(question).tools(tools).call().content();
        return answer + "\n\nSources: " + (used.isEmpty() ? "none" : String.join(", ", used));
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
            used.add(getToolDefinition().name().replaceFirst("^opsdesk_", ""));
            return tool.call(input, context);
        }
    }
}
