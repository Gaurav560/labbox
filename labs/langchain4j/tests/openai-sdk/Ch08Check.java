package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.openai.client.OpenAIClient;
import com.openai.client.okhttp.OpenAIOkHttpClient;
import com.openai.models.chat.completions.ChatCompletionCreateParams;
import com.setu.Sdk;

import tools.jackson.databind.JsonNode;

class Ch08Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void sdkClient() {
        R.task("sdk_client", () -> {
            FAKE.reset();
            OpenAIClient client;
            try {
                client = Sdk.client(FAKE.baseUrl(), "lab-key-8");
            } catch (RuntimeException e) {
                R.fail("sdk_client", "The client could not be built: " + R.shortError(R.cause(e)) + ". Give the builder the two parameters of the method, baseUrl and apiKey. (fromEnv() does not use them: it reads the environment, and Check's machine has no key there.)",
                        "a client with the address and the key from the parameters", R.shortError(e));
                return;
            }
            if (client == null) {
                R.fail("sdk_client", "Sdk.client returned null. Build a client with OpenAIOkHttpClient.builder(), give the builder the address and the key, and return it.");
                return;
            }
            try {
                client.chat().completions().create(ChatCompletionCreateParams.builder().model("ai-chat").addUserMessage("ping").build());
            } catch (RuntimeException e) {
                R.fail("sdk_client", "A request through your client did not reach the server at baseUrl. Give baseUrl to the builder as it is: the SDK adds /chat/completions by itself.",
                        "a call to " + FAKE.baseUrl() + "/chat/completions", FAKE.wrongAddress() == null ? R.shortError(e) : "a call to " + FAKE.wrongAddress());
                return;
            }
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("sdk_client", "A request through your client went to another server. Give the builder the address in baseUrl.");
                return;
            }
            String auth = FAKE.authorizations.isEmpty() ? null : FAKE.authorizations.get(FAKE.authorizations.size() - 1);
            if (!"Bearer lab-key-8".equals(auth)) {
                R.fail("sdk_client", String.valueOf(auth).contains("lab-key-8") ? "The key arrived with something added to it. The SDK writes the word Bearer itself: give the builder apiKey as it is."
                        : "The client reached the server without the right key: pass apiKey to the builder.", "Bearer lab-key-8", String.valueOf(auth));
                return;
            }
            R.pass("sdk_client", "A typed client for any OpenAI-compatible server: here the gateway, in production OpenAI itself.");
        });
    }

    @Test
    void sdkAsk() {
        R.task("sdk_ask", () -> {
            FAKE.reset();
            FAKE.script = body -> FakeOpenAi.Reply.text("We run the Ghat Express, the Konkan Breeze and the Monsoon Mail.");
            OpenAIClient client = OpenAIOkHttpClient.builder().baseUrl(FAKE.baseUrl()).apiKey("k").build();
            String got;
            try {
                got = Sdk.ask(client, "Which trains do you run?");
            } catch (RuntimeException e) {
                if (!FAKE.chatRequests.isEmpty()) throw e;
                R.fail("sdk_ask", "The question did not go through the client that ask was given: " + R.stopped(e) + ". Use the parameter client, not a client of your own.", "a request through client", R.shortError(R.cause(e)));
                return;
            }
            if (FAKE.chatRequests.size() > 1) {
                R.fail("sdk_ask", "One question went to the model " + FAKE.chatRequests.size() + " times, and every call costs money. Call create(params) once, and keep the completion in a variable.", "1 request", FAKE.chatRequests.size() + " requests");
                return;
            }
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("sdk_ask", "Sdk.ask did not call the model. Build ChatCompletionCreateParams and pass them to client.chat().completions().create(...).");
                return;
            }
            JsonNode req = FAKE.chat(-1);
            if (!"ai-chat".equals(req.path("model").asString())) {
                R.fail("sdk_ask", "Use the model \"ai-chat\": .model(\"ai-chat\") on the params builder.", "ai-chat", req.path("model").asString());
                return;
            }
            List<String> system = FakeOpenAi.texts(req, "system");
            List<String> user = FakeOpenAi.texts(req, "user");
            if (system.isEmpty() || !system.get(0).contains("You are Setu")) {
                R.fail("sdk_ask", "Send Setu's instructions first, with .addSystemMessage(SYSTEM).", "a system message with SYSTEM", system.toString());
                return;
            }
            if (!List.of("Which trains do you run?").equals(user)) {
                R.fail("sdk_ask", "Send the question as the user message, with .addUserMessage(question).", "[Which trains do you run?]", user.toString());
                return;
            }
            if (!FakeOpenAi.systemFirst(req)) {
                R.fail("sdk_ask", "Both messages arrived, but in the wrong order. Setu's instructions come first, then the question.", "system, user", "user, system");
                return;
            }
            if (!"We run the Ghat Express, the Konkan Breeze and the Monsoon Mail.".equals(got)) {
                R.fail("sdk_ask", "Return the text of the first choice's message. The text is an Optional<String>: .orElse(\"\") gives the text itself.",
                        "We run the Ghat Express, the Konkan Breeze and the Monsoon Mail.", String.valueOf(got));
                return;
            }
            // A message without text (the model asks for a tool): the program must not crash.
            FAKE.reset();
            FAKE.script = body -> FakeOpenAi.Reply.tool("find_trains", "{}");
            String none;
            try {
                none = Sdk.ask(client, "Which trains do you run?");
            } catch (RuntimeException e) {
                R.fail("sdk_ask", "The answer is right when the model sends text. When a message has no text, ask must return an empty text, not fail: content() is an Optional, so use .orElse(\"\").",
                        "an empty text", R.shortError(e));
                return;
            }
            if (!"".equals(none)) {
                R.fail("sdk_ask", "When a message has no text, ask must return an empty text: .orElse(\"\").", "an empty text", String.valueOf(none));
                return;
            }
            // Only a missing text becomes "": an error of the server must stay visible.
            FAKE.reset();
            FAKE.script = body -> FakeOpenAi.Reply.error(401, "Invalid lab key.");
            String hidden;
            try {
                hidden = Sdk.ask(client, "Which trains do you run?");
            } catch (RuntimeException e) {
                hidden = null;
            }
            if (hidden != null) {
                R.fail("sdk_ask", "The server refused the key (status 401), and ask returned \"" + hidden + "\", as if the model had answered. Only a message without a text becomes an empty text. Do not catch the exceptions of the SDK here: whoever calls ask must learn that something is broken.",
                        "an exception", "\"" + hidden + "\"");
                return;
            }
            R.pass("sdk_ask", "The same call as chapter 7, with typed builders and no JSON by hand.");
        });
    }
}
