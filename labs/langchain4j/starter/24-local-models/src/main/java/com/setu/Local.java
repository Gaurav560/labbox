package com.setu;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.router.ChatModelRoutingResult;
import dev.langchain4j.model.chat.router.RoutingChatModel;
import dev.langchain4j.model.ollama.OllamaChatModel;

/** A model on your own machine, and a model that sends each request to the right model. */
public final class Local {

    private Local() {
    }

    // TODO (task ollama_model): a chat model served by Ollama at baseUrl, with the given model name, and as steady as
    //   possible (temperature zero).
    public static ChatModel ollama(String baseUrl, String modelName) {
        return null;
    }

    // TODO (task routing_model): every message goes to the large model. Return a RoutingChatModel that chooses:
    //   route "simple" (greetings and short questions) is the small model, for messages of up to 120 characters;
    //   route "complex" (long questions and complaints) is the large model, for anything longer.
    //   When a router cannot decide, the complex route answers. lastLength below counts the characters of
    //   the passenger's message.
    public static ChatModel routing(ChatModel small, ChatModel large) {
        return large;
    }

    /** How long the passenger's last message is, in characters. */
    static int lastLength(dev.langchain4j.model.chat.request.ChatRequest request) {
        var messages = request.messages();
        var last = messages.get(messages.size() - 1);
        return last instanceof dev.langchain4j.data.message.UserMessage u ? u.singleText().length() : 0;
    }
}
