package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Desk;
import com.setu.Models;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import tools.jackson.databind.JsonNode;

class Ch09Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void chatModel() {
        R.task("chat_model", () -> {
            FAKE.reset();
            ChatModel model = Models.chatModel(FAKE.baseUrl(), "lab-key-9");
            if (model == null) {
                R.fail("chat_model", "Models.chatModel returned null. Build an OpenAiChatModel with its builder: the address, the key and the model name.");
                return;
            }
            String got;
            try {
                got = model.chat("Hello");
            } catch (RuntimeException e) {
                R.fail("chat_model", FAKE.wrongAddress() != null
                        ? "The request went to an address that the server does not have. Give the builder baseUrl as it is: LangChain4j adds /chat/completions by itself."
                        : "The request did not reach the server at baseUrl. Give baseUrl to the builder; without it, the model calls OpenAI's own address, and your lab machine has no internet.",
                        "a call to " + FAKE.baseUrl() + "/chat/completions", FAKE.wrongAddress() == null ? R.shortError(e) : "a call to " + FAKE.wrongAddress());
                return;
            }
            JsonNode req = FAKE.chat(-1);
            if (!"ai-chat".equals(req.path("model").asString())) {
                R.fail("chat_model", "The model name must be \"ai-chat\", the alias of this course's model.", "ai-chat", req.path("model").asString());
                return;
            }
            String auth = FAKE.authorizations.get(FAKE.authorizations.size() - 1);
            if (!"Bearer lab-key-9".equals(auth)) {
                R.fail("chat_model", "The request reached the server without your key. Give the builder the apiKey too.", "Bearer lab-key-9", String.valueOf(auth));
                return;
            }
            if (!"Hello from the fake model.".equals(got)) {
                R.fail("chat_model", "model.chat(\"Hello\") did not return the model's text.", "Hello from the fake model.", String.valueOf(got));
                return;
            }
            R.pass("chat_model", "Your first LangChain4j model. Notice the type you return: ChatModel, an interface any provider can implement.");
        });
    }

    @Test
    void systemMessage() {
        R.task("system_message", () -> {
            FAKE.reset();
            FAKE.script = body -> FakeOpenAi.Reply.text("Hello! I am Setu, the help desk assistant of Sahyadri Rail.");
            ChatModel model = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            String got = Desk.ask(model, "Who are you?");
            JsonNode req = FAKE.chat(-1);
            List<String> system = FakeOpenAi.texts(req, "system");
            List<String> user = FakeOpenAi.texts(req, "user");
            if (FAKE.chatRequests.size() > 1) {
                R.fail("system_message", "For one question the model was called " + FAKE.chatRequests.size() + " times. It remembers nothing from one call to the next, and every call costs money: send both messages together, in one call.", "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            if (system.isEmpty()) {
                R.fail("system_message", "The model got no system message, so it does not know it is Setu. Send SYSTEM as a system message, before the question.");
                return;
            }
            if (!system.get(0).contains("You are Setu")) {
                R.fail("system_message", "The system message should be SYSTEM, Setu's instructions.", "You are Setu, ...", system.get(0));
                return;
            }
            if (!List.of("Who are you?").equals(user)) {
                R.fail("system_message", "Send the question, unchanged, as a user message after the system message.", "[Who are you?]", user.toString());
                return;
            }
            if (!FakeOpenAi.systemFirst(req)) {
                R.fail("system_message", "Both messages arrived, but in the wrong order. Setu's instructions come first, then the question.", "system, user", "user, system");
                return;
            }
            if (!"Hello! I am Setu, the help desk assistant of Sahyadri Rail.".equals(got)) {
                R.fail("system_message", "Return only the answer's text. With messages, model.chat(...) gives a ChatResponse; the answer is the text of its AiMessage.",
                        "Hello! I am Setu, ...", String.valueOf(got));
                return;
            }
            R.pass("system_message", "Instructions in a system message, the question in a user message: the shape of almost every AI feature.");
        });
    }
}
