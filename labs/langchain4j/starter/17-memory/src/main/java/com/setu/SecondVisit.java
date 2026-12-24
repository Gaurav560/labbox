package com.setu;

import java.nio.file.Path;

import dev.langchain4j.memory.chat.MessageWindowChatMemory;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.service.AiServices;

/**
 * Meera's conversation, kept in a file. Run it twice:  mvn -q compile exec:java -Dexec.mainClass=com.setu.SecondVisit
 * The second run is a new program. All it can know about Meera is what the first one wrote down.
 */
public class SecondVisit {

    public static void main(String[] args) {
        FileChatMemoryStore store = new FileChatMemoryStore(Path.of("conversations"));
        ChatModel model = Models.chatModel(System.getenv("OPENAI_BASE_URL"), System.getenv("OPENAI_API_KEY"));
        PassengerDesk desk = AiServices.builder(PassengerDesk.class)
                .chatModel(model)
                .chatMemoryProvider(id -> MessageWindowChatMemory.builder().id(id).maxMessages(10)
                        .chatMemoryStore(store)
                        .build())
                .build();

        int known = store.getMessages("meera").size();
        System.out.println("messages in Meera's file: " + known);
        String message = known == 0 ? "I am Meera. I left my blue umbrella on the Monsoon Mail." : "What did I leave on the train?";
        System.out.println("> " + message);
        System.out.println(desk.chat("meera", message));
    }
}
