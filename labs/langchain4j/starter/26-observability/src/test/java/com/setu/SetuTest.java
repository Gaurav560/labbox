package com.setu;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import java.util.List;

import org.junit.jupiter.api.Test;

import dev.langchain4j.data.message.AiMessage;
import dev.langchain4j.data.message.SystemMessage;
import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.request.ChatRequest;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.service.AiServices;

/** Setu's own tests: no real model, so no network, no key and no cost. Run them with  mvn test */
class SetuTest {

    /** Gives the same answer to every question, and keeps the last request, so a test can look at it. */
    static class FakeModel implements ChatModel {

        ChatRequest asked;

        @Override
        public ChatResponse doChat(ChatRequest request) {
            asked = request;
            return ChatResponse.builder().aiMessage(AiMessage.from("It leaves Pune at 07:15.")).build();
        }
    }

    final FakeModel model = new FakeModel();
    final Assistant setu = AiServices.create(Assistant.class, model);

    @Test
    void theInstructionsGoFirstThenTheQuestion() {
        String answer = setu.chat("When does the Ghat Express leave Pune?");

        assertEquals("It leaves Pune at 07:15.", answer);
        assertInstanceOf(SystemMessage.class, model.asked.messages().get(0));
        assertEquals(UserMessage.from("When does the Ghat Express leave Pune?"), model.asked.messages().get(1));
    }

    @Test
    void oneRightAnswerOutOfTwoIsHalf() {
        List<Eval.Golden> golden = List.of(
                new Eval.Golden("When does the Ghat Express leave Pune?", "07:15"),
                new Eval.Golden("How much is a ticket to Karjat?", "140"));

        assertEquals(0.5, Eval.passRate(setu, golden));
    }
}
