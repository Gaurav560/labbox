package com.setu.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Assistant;
import com.setu.Desk;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.service.AiServices;
import dev.langchain4j.service.IllegalConfigurationException;
import tools.jackson.databind.JsonNode;

class Ch13Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static ChatModel model() {
        return OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
    }

    @Test
    void aiService() {
        R.task("ai_service", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("Hello! I am Setu.");
            Assistant setu = Desk.assistant(model());
            if (setu == null) {
                R.fail("ai_service", "Desk.assistant returned null. LangChain4j's AiServices can write the class for you: give it the interface and the model, and return what it makes.");
                return;
            }
            boolean made = java.lang.reflect.Proxy.isProxyClass(setu.getClass())
                    && java.lang.reflect.Proxy.getInvocationHandler(setu).getClass().getName().startsWith("dev.langchain4j.");
            if (!made) {
                R.fail("ai_service", "Your assistant answers, but you wrote its code yourself. Let LangChain4j make the implementation of Assistant, with AiServices.",
                        "an object made by AiServices", setu.getClass().getName());
                return;
            }
            String got;
            try {
                got = setu.chat("Who are you?");
            } catch (RuntimeException e) {
                if (!FAKE.chatRequests.isEmpty()) throw e;
                R.fail("ai_service", "The question did not reach the model that Desk.assistant was given. Hand its parameter model to AiServices, not another model.",
                        "a question to the given model", R.shortError(R.cause(e)));
                return;
            }
            if (FAKE.chatRequests.isEmpty() || !FakeOpenAi.texts(FAKE.chat(-1), "user").equals(List.of("Who are you?"))) {
                R.fail("ai_service", "Calling chat(...) on your assistant should send the question to the model as the user message.");
                return;
            }
            if (!"Hello! I am Setu.".equals(got)) {
                R.fail("ai_service", "chat(...) should return the model's answer.", "Hello! I am Setu.", String.valueOf(got));
                return;
            }
            R.pass("ai_service", "An interface and one line: LangChain4j made the implementation, request, response and all.");
        });
    }

    @Test
    void systemAnnotation() {
        R.task("system_annotation", () -> {
            FAKE.reset();
            try {
                AiServices.create(Assistant.class, model()).chat("Hello");
            } catch (IllegalConfigurationException e) {
                R.fail("system_annotation", "LangChain4j cannot use the annotation: " + R.firstLine(e)
                        + ". Give fromResource the file's name alone, setu-system.txt: Maven puts everything from src/main/resources on the classpath.");
                return;
            }
            JsonNode req = FAKE.chat(-1);
            List<String> system = FakeOpenAi.texts(req, "system");
            String want = Files.readString(Path.of("src/main/resources/setu-system.txt")).strip();
            if (system.isEmpty() && String.join("", FakeOpenAi.texts(req, "user")).strip().equals(want)) {
                R.fail("system_annotation", "The text of setu-system.txt arrived as the user message, and the passenger's question is gone. @UserMessage describes the question; the instructions need the other annotation, @SystemMessage.");
                return;
            }
            if (system.isEmpty()) {
                R.fail("system_annotation", "The model got no system message. Put an annotation on chat(...) in Assistant.java that takes the instructions from the file setu-system.txt. The annotation is in the package dev.langchain4j.service.");
                return;
            }
            if (!want.equals(system.get(0).strip())) {
                R.fail("system_annotation", "The model got a system message, but not the text of setu-system.txt. Let the annotation read the file (fromResource), so that a change of the file changes Setu.", want, system.get(0));
                return;
            }
            R.pass("system_annotation", "Instructions in a resource file, attached by an annotation: no prompt text mixed into your Java code.");
        });
    }
}
