package com.setu;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.service.AiServices;

/** Where Setu's AI Service is made. */
public final class Desk {

    private Desk() {
    }

    // TODO (task ai_service): Assistant is only an interface: nobody has written its chat method. Let LangChain4j make an
    //   object that implements it, using this model.
    public static Assistant assistant(ChatModel model) {
        return null;
    }
}
