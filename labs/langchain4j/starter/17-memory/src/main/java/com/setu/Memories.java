package com.setu;

import dev.langchain4j.memory.chat.MessageWindowChatMemory;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.service.AiServices;

/** Conversations that remember, one passenger or many. */
public final class Memories {

    private Memories() {
    }

    // TODO (task window_memory): this Assistant forgets everything between two questions. Give it one memory that keeps
    //   the last 10 messages.
    public static Assistant assistant(ChatModel model) {
        return AiServices.create(Assistant.class, model);
    }

    // TODO (task memory_per_passenger): this desk serves many passengers, and none may see another's conversation.
    //   Give the builder a provider that makes a memory of 10 messages for each passenger's id. The memory must
    //   know its id.
    public static PassengerDesk desk(ChatModel model) {
        return AiServices.create(PassengerDesk.class, model);
    }
}
