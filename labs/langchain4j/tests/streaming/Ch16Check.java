package com.setu.check;

import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.StreamingAssistant;
import com.setu.Streams;

import dev.langchain4j.model.chat.StreamingChatModel;
import dev.langchain4j.model.chat.request.ChatRequest;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.chat.response.StreamingChatResponseHandler;
import dev.langchain4j.model.openai.OpenAiStreamingChatModel;
import dev.langchain4j.service.AiServices;

class Ch16Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();
    static final String ANSWER = "Trains slow down on a ghat because the climb is steep.";

    @AfterAll
    static void stop() { FAKE.stop(); }

    static StreamingChatModel model() {
        return OpenAiStreamingChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
    }

    /** The server answers with an error: the future must complete with that error. Returns null when it does, else what the caller sees. */
    static String whenTheServerFails(java.util.function.Supplier<CompletableFuture<?>> call) throws InterruptedException {
        FAKE.script = b -> FakeOpenAi.Reply.error(500, "the model server is down");
        try {
            return "a normal answer: " + call.get().get(5, TimeUnit.SECONDS);
        } catch (java.util.concurrent.TimeoutException e) {
            return "still waiting after 5 seconds";
        } catch (java.util.concurrent.CancellationException e) {
            return "a cancelled future, without the reason";
        } catch (java.util.concurrent.ExecutionException | RuntimeException e) {
            for (Throwable t = e; t != null; t = t.getCause()) if (String.valueOf(t.getMessage()).contains("the model server is down")) return null;
            return "another error: " + R.shortError(e.getCause() == null ? e : e.getCause());
        }
    }

    static String afterAnError(String seen) {
        return seen.startsWith("still") ? "But when the server replies with an error, your future never completes, and the program would wait forever. In onError, give the error to the future."
                : "But when the server replies with an error, the caller does not learn it: the future brings " + seen + ". In onError, complete the future exceptionally, with the error that arrives there.";
    }

    /** A model that says one word, and looks whether it was handed on before it says the next. */
    static final class Halting implements StreamingChatModel {
        final List<String> heard = new CopyOnWriteArrayList<>();
        volatile boolean keptBack;

        @Override
        public void doChat(ChatRequest request, StreamingChatResponseHandler handler) {
            var context = new dev.langchain4j.model.chat.response.PartialResponseContext(new dev.langchain4j.model.chat.response.StreamingHandle() {
                @Override
                public void cancel() { }

                @Override
                public boolean isCancelled() { return false; }
            });
            handler.onPartialResponse(new dev.langchain4j.model.chat.response.PartialResponse("Trains "), context);
            keptBack = heard.isEmpty();
            handler.onPartialResponse(new dev.langchain4j.model.chat.response.PartialResponse("slow down."), context);
            handler.onCompleteResponse(ChatResponse.builder().aiMessage(dev.langchain4j.data.message.AiMessage.from("Trains slow down.")).build());
        }
    }

    /** A model that has not said anything yet: it takes the handler and never calls it. */
    static final class Silent implements StreamingChatModel {
        @Override
        public void doChat(ChatRequest request, StreamingChatResponseHandler handler) { }
    }

    /** Whether the method gives its future back while the model is still silent. */
    static boolean returnsAtOnce(java.util.function.Supplier<CompletableFuture<?>> call) throws InterruptedException {
        try {
            CompletableFuture.supplyAsync(call).get(5, TimeUnit.SECONDS);
            return true;
        } catch (java.util.concurrent.TimeoutException e) {
            return false;
        } catch (java.util.concurrent.ExecutionException e) {
            return true;
        }
    }

    /** Gives the pieces up to three seconds to arrive: a future that is filled too early comes back before the last of them. */
    static boolean allArrive(List<String> pieces) throws InterruptedException {
        for (int i = 0; i < 30 && !ANSWER.equals(String.join("", pieces)); i++) Thread.sleep(100);
        return ANSWER.equals(String.join("", pieces));
    }

    /** The question that reached the model. */
    static String asked() { return String.join(" / ", FakeOpenAi.texts(FAKE.chat(-1), "user")); }

    @Test
    void streamTokens() {
        R.task("stream_tokens", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text(ANSWER);
            List<String> pieces = new CopyOnWriteArrayList<>();
            CompletableFuture<ChatResponse> f = Streams.stream(model(), "Why slow?", pieces::add);
            if (f == null) {
                R.fail("stream_tokens", "stream returned null. Return the future that your handler fills: the caller gets it at once, and waits on it.");
                return;
            }
            ChatResponse r;
            try {
                r = f.get(10, TimeUnit.SECONDS);
            } catch (java.util.concurrent.TimeoutException e) {
                R.fail("stream_tokens", FAKE.chatRequests.isEmpty()
                        ? "The model was never asked. Call the streaming model's chat method with the question and your handler."
                        : "The model answered, but the future never completed. When the complete response arrives (onCompleteResponse), put it into the future.");
                return;
            }
            boolean all = allArrive(pieces);
            if (pieces.isEmpty()) {
                R.fail("stream_tokens", "onToken got nothing. In onPartialResponse, pass each piece to onToken.accept(...).", "one call for each piece", "no call");
                return;
            }
            String held = r == null || r.aiMessage() == null ? "nothing" : r.aiMessage().text();
            if (!ANSWER.equals(held)) {
                R.fail("stream_tokens", (all ? "Every piece reached onToken, but the" : "The") + " future does not hold the whole answer. It can be filled only once, and the first value stays. So fill it in onCompleteResponse, with the response that arrives there, and never in onPartialResponse.",
                        ANSWER, held);
                return;
            }
            if (!all || pieces.size() < 2) {
                R.fail("stream_tokens", "onToken must get every piece once, at the moment when it arrives: in onPartialResponse, pass it to onToken.accept(...).", "[Trains , slow , down , ...]", String.valueOf(pieces));
                return;
            }
            if (!"Why slow?".equals(asked())) {
                R.fail("stream_tokens", "The answer streams well, but the model got another question than the one that was asked. Send it the parameter question.", "Why slow?", asked());
                return;
            }
            if (FAKE.chatRequests.size() > 1) {
                R.fail("stream_tokens", "The answer streams well, but the model was asked " + FAKE.chatRequests.size() + " times for one question, and every call costs money. Ask once.", "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            Halting slow = new Halting();
            Streams.stream(slow, "Why slow?", slow.heard::add).get(5, TimeUnit.SECONDS);
            if (slow.keptBack) {
                R.fail("stream_tokens", "All pieces reach onToken, but only when the answer is complete: the passenger waits as long as without streaming. Hand each piece on in the moment it arrives, in onPartialResponse.",
                        "the first piece, before the second one is there", "nothing until the end");
                return;
            }
            String seen = whenTheServerFails(() -> Streams.stream(model(), "Why slow?", p -> { }));
            if (seen != null) {
                R.fail("stream_tokens", "The answer streams well. " + afterAnError(seen), "a future that completes with the error", seen);
                return;
            }
            if (!returnsAtOnce(() -> Streams.stream(new Silent(), "Why slow?", p -> { }))) {
                R.fail("stream_tokens", "The answer streams well, but your method waits for its end before it returns, so its caller has to wait too. Return the future at once and let the handler fill it later: no get() and no join() in here.",
                        "a future, before the model has said a word", "still waiting after 5 seconds");
                return;
            }
            R.pass("stream_tokens", "Each piece arrived as the model wrote it, then the complete response with its usage: streaming, the low-level way.");
        });
    }

    @Test
    void tokenStream() {
        R.task("token_stream", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text(ANSWER);
            StreamingAssistant setu = AiServices.create(StreamingAssistant.class, model());
            List<String> pieces = new CopyOnWriteArrayList<>();
            String got;
            try {
                got = Streams.ask(setu, "Why slow?", pieces::add).get(10, TimeUnit.SECONDS);
            } catch (java.util.concurrent.TimeoutException e) {
                R.fail("token_stream", FAKE.chatRequests.isEmpty()
                        ? "The model was never asked. A TokenStream does nothing until you start it: set its callbacks first, then call start()."
                        : "The model answered, but the future never completed. In onCompleteResponse, put the whole answer's text into the future.");
                return;
            }
            if (!allArrive(pieces) || pieces.size() < 2) {
                R.fail("token_stream", "onToken must get every piece once, at the moment when it arrives: hand it on in onPartialResponse.", "[Trains , slow , down , ...]", String.valueOf(pieces));
                return;
            }
            if (!ANSWER.equals(got)) {
                R.fail("token_stream", "Complete the future with the whole answer's text: response.aiMessage().text(), in onCompleteResponse. (Filled in onPartialResponse, it holds only the first piece: a future takes one value and keeps it.)", ANSWER, String.valueOf(got));
                return;
            }
            if (!"Why slow?".equals(asked())) {
                R.fail("token_stream", "The answer streams well, but the model got another question than the one that was asked. Give setu.chat the parameter question.", "Why slow?", asked());
                return;
            }
            if (FAKE.chatRequests.size() > 1) {
                R.fail("token_stream", "The answer streams well, but the model was asked " + FAKE.chatRequests.size() + " times for one question, and every call costs money. Ask once.", "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            Halting slow = new Halting();
            Streams.ask(AiServices.create(StreamingAssistant.class, slow), "Why slow?", slow.heard::add).get(5, TimeUnit.SECONDS);
            if (slow.keptBack) {
                R.fail("token_stream", "All pieces reach onToken, but only when the answer is complete: the passenger waits as long as without streaming. Hand each piece on in the moment it arrives, in onPartialResponse.",
                        "the first piece, before the second one is there", "nothing until the end");
                return;
            }
            String seen = whenTheServerFails(() -> Streams.ask(setu, "Why slow?", p -> { }));
            if (seen != null) {
                R.fail("token_stream", "The answer streams well. " + afterAnError(seen), "a future that completes with the error", seen);
                return;
            }
            if (!returnsAtOnce(() -> Streams.ask(AiServices.create(StreamingAssistant.class, new Silent()), "Why slow?", p -> { }))) {
                R.fail("token_stream", "The answer streams well, but your method waits for its end before it returns, so its caller has to wait too. Return the future at once and let the callbacks fill it later: no get() and no join() in here.",
                        "a future, before the model has said a word", "still waiting after 5 seconds");
                return;
            }
            R.pass("token_stream", "An AI Service that streams: the method returns a TokenStream, and start() sets the words flowing.");
        });
    }
}
