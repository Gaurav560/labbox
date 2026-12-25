package com.setu.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Tuned;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.openai.OpenAiChatModel;
import tools.jackson.databind.JsonNode;

class Ch10Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void steadyModel() {
        R.task("steady_model", () -> {
            FAKE.reset();
            ChatModel model = Tuned.steadyModel(FAKE.baseUrl(), "office-key-4");
            if (model == null) {
                R.fail("steady_model", "steadyModel returned null. Keep the builder of the starter file, and give it a temperature.");
                return;
            }
            try {
                model.chat("A slogan, please.");
            } catch (RuntimeException e) {
                if (!FAKE.chatRequests.isEmpty()) throw e;
                R.fail("steady_model", "The request did not reach the server at baseUrl. The address, the key and the model name stay as they are in the starter file; without baseUrl, the model calls OpenAI's own address, and your lab machine has no internet.",
                        "a call to " + FAKE.baseUrl(), R.shortError(R.cause(e)));
                return;
            }
            JsonNode req = FAKE.chat(-1);
            JsonNode t = req.path("temperature");
            if (t.isMissingNode() || t.isNull()) {
                R.fail("steady_model", "The request has no temperature, so the model uses its default (1.0). Add .temperature(0.0) to the builder.", "temperature 0.0", "not set");
                return;
            }
            if (t.asDouble() != 0.0) {
                R.fail("steady_model", "Temperature should be 0.0 for steady, repeatable answers.", "0.0", t.asString());
                return;
            }
            if (!"ai-chat".equals(req.path("model").asString())) {
                R.fail("steady_model", "Keep the model name \"ai-chat\".", "ai-chat", req.path("model").asString());
                return;
            }
            String key = FAKE.authorizations.get(FAKE.authorizations.size() - 1);
            if (!"Bearer office-key-4".equals(key)) {
                R.fail("steady_model", "The temperature is right, but the request came without your key. Keep apiKey on the builder.", "Bearer office-key-4", key.equals("null") ? "no key" : key);
                return;
            }
            String effort = req.path("reasoning_effort").asString("none");
            if (!effort.equals("none")) {
                R.fail("steady_model", "The temperature is right, but a model that thinks takes none: with reasoning effort \"" + effort
                        + "\" gpt-6-luna refuses the request (\"'temperature' does not support 0.0 with this model\"). Leave reasoningEffort out here.", "no reasoning effort", effort);
                return;
            }
            R.pass("steady_model", "Temperature 0: the likeliest token every time. Right for facts, timetables and data extraction.");
        });
    }

    /** The limit in a request: older models call it max_tokens, newer ones max_completion_tokens. */
    static JsonNode limit(JsonNode request) {
        return request.has("max_completion_tokens") ? request.path("max_completion_tokens") : request.path("max_tokens");
    }

    @Test
    void shortAnswer() {
        R.task("short_answer", () -> {
            FAKE.reset();
            ChatModel model = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            ChatResponse r = Tuned.ask(model, "Describe the journey to Ratnagiri.", 20);
            JsonNode req = FAKE.chat(-1);
            JsonNode max = limit(req);
            if (FAKE.chatRequests.size() > 1) {
                R.fail("short_answer", "One question went to the model " + FAKE.chatRequests.size() + " times, and every call costs money. Send the request once, and keep its response in a variable if you need it twice.", "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            if (max.isMissingNode() || max.isNull()) {
                R.fail("short_answer", "The request has no limit on the answer's length. Put the two messages and the limit into a ChatRequest, and send that request.", "20", "no limit");
                return;
            }
            if (max.asInt() != 20) {
                R.fail("short_answer", "ask was called with maxTokens = 20, but the request carries another limit. Use the maxTokens parameter, not a fixed number.", "20", max.asString());
                return;
            }
            if (!String.join(" ", FakeOpenAi.texts(req, "system")).contains("Setu") || !FakeOpenAi.texts(req, "user").contains("Describe the journey to Ratnagiri.")) {
                R.fail("short_answer", "Keep both messages in the request, as before: Setu's instructions (SYSTEM) as a system message, and the question alone as a user message.");
                return;
            }
            if (!FakeOpenAi.systemFirst(req)) {
                R.fail("short_answer", "Both messages arrived, but in the wrong order. Setu's instructions come first, then the question.");
                return;
            }
            if (r == null) {
                R.fail("short_answer", "ask returned null. Return the ChatResponse that model.chat(...) gives you.");
                return;
            }
            if (r.finishReason() == null || r.aiMessage() == null || !"Hello from the fake model.".equals(r.aiMessage().text())) {
                R.fail("short_answer", "The response that came back is not the one that the model gave: "
                        + (r.finishReason() == null ? "its finish reason is gone, and the caller wants to read it." : "its text is another one.") + " Return the whole ChatResponse of model.chat(...), as it is.");
                return;
            }
            // A second call with another limit: a fixed 20 in the code is right only once.
            Tuned.ask(model, "Describe the journey to Karjat.", 75);
            max = limit(FAKE.chat(-1));
            if (max.asInt() != 75) {
                R.fail("short_answer", "The limit is right for 20 tokens, but a second call with maxTokens = 75 sent another number. Use the maxTokens parameter, not a fixed number.", "75", max.asString("no limit"));
                return;
            }
            R.pass("short_answer", "A limit for one request, without changing the model: ChatRequest overrides the model's defaults.");
        });
    }
}
