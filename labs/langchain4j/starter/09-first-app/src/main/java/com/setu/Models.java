package com.setu;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;

/** Where Setu gets its chat model. */
public final class Models {

    private Models() {
    }

    // TODO (task chat_model): a chat model that talks to the server at baseUrl, with the key apiKey. The model's name is
    //   "ai-chat", the alias of this course.
    public static ChatModel chatModel(String baseUrl, String apiKey) {
        return null;
    }
}
