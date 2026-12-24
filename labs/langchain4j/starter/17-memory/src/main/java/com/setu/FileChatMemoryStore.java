package com.setu;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import dev.langchain4j.data.message.ChatMessage;
import dev.langchain4j.data.message.ChatMessageDeserializer;
import dev.langchain4j.data.message.ChatMessageSerializer;
import dev.langchain4j.store.memory.chat.ChatMemoryStore;

/** Keeps each conversation in a file of its own, so that it is still there after a restart. */
public final class FileChatMemoryStore implements ChatMemoryStore {

    private final Path folder;

    public FileChatMemoryStore(Path folder) {
        this.folder = folder;
    }

    /** What was said so far. An id that is new has no file yet, and an empty conversation. */
    @Override
    public List<ChatMessage> getMessages(Object id) {
        try {
            Path file = file(id);
            return Files.exists(file) ? ChatMessageDeserializer.messagesFromJson(Files.readString(file)) : List.of();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** The memory calls this after every new message, with all the messages that it still keeps. */
    @Override
    public void updateMessages(Object id, List<ChatMessage> messages) {
        try {
            Files.createDirectories(folder);
            Files.writeString(file(id), ChatMessageSerializer.messagesToJson(messages));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @Override
    public void deleteMessages(Object id) {
        try {
            Files.deleteIfExists(file(id));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** An id comes from outside. Encoded, a name like "../pom" stays a file name and reaches no other folder. */
    private Path file(Object id) {
        return folder.resolve(URLEncoder.encode(id.toString(), StandardCharsets.UTF_8) + ".json");
    }
}
