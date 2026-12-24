package com.setu;

import java.util.concurrent.CompletableFuture;
import java.util.function.Consumer;

import dev.langchain4j.model.chat.StreamingChatModel;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.chat.response.StreamingChatResponseHandler;
import dev.langchain4j.model.openai.OpenAiStreamingChatModel;
import dev.langchain4j.service.TokenStream;

/** Answers that appear word by word, as the model writes them. */
public final class Streams {

    private Streams() {
    }

    public static StreamingChatModel streamingModel(String baseUrl, String apiKey) {
        return OpenAiStreamingChatModel.builder()
                .baseUrl(baseUrl)
                .apiKey(apiKey)
                .modelName("ai-chat")
                .build();
    }

    // TODO (task stream_tokens): ask the model, and return a future at once. While the model writes, onToken gets each
    //   piece. When the answer is complete, the future gets the whole ChatResponse. If the call fails, the future
    //   gets the error, so nobody waits forever.
    public static CompletableFuture<ChatResponse> stream(StreamingChatModel model, String question, Consumer<String> onToken) {
        return new CompletableFuture<>();
    }

    // TODO (task token_stream): the same promise with the AI Service: each piece to onToken, the whole answer's text into
    //   the future at the end, or the error if the call fails. Remember that a TokenStream waits until it is started.
    public static CompletableFuture<String> ask(StreamingAssistant setu, String question, Consumer<String> onToken) {
        return new CompletableFuture<>();
    }
}
