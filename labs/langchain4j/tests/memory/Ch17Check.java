package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Assistant;
import com.setu.Memories;
import com.setu.PassengerDesk;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import tools.jackson.databind.JsonNode;

class Ch17Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static ChatModel model() {
        return OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
    }

    @Test
    void windowMemory() {
        R.task("window_memory", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("Noted.");
            Assistant setu = Memories.assistant(model());
            setu.chat("My name is Meera.");
            setu.chat("What is my name?");
            JsonNode req = FAKE.chat(-1);
            List<String> users = FakeOpenAi.texts(req, "user");
            if (!users.contains("My name is Meera.")) {
                R.fail("window_memory", "The second request did not include the first message, so Setu forgot it. AiServices.create makes a service without a memory: use the builder, and give it the model and a chatMemory. One memory must serve every question, so do not make a new one inside each call. (If yours has a memory, it holds too little, or it is emptied: it should keep the last 10 messages.)",
                        "[My name is Meera., What is my name?]", users.toString());
                return;
            }
            if (!FakeOpenAi.texts(req, "assistant").contains("Noted.")) {
                R.fail("window_memory", "The history should include Setu's own earlier answer too: the memory keeps both sides.");
                return;
            }
            if (FAKE.chatRequests.size() != 2) {
                R.fail("window_memory", "Two questions went to the model in " + FAKE.chatRequests.size() + " calls. Every call costs money, and the memory now holds the questions twice. Ask the model once for each question.", "2 calls", FAKE.chatRequests.size() + " calls");
                return;
            }
            for (int i = 0; i < 12; i++) setu.chat("Message " + i);
            int sent = FAKE.chat(-1).path("messages").size();
            if (sent != 11) {
                R.fail("window_memory", (sent > 11 ? "The memory keeps too much" : "The memory keeps too little") + ": after 14 questions the request had " + sent
                        + " messages. With a window of 10 messages it has 11: the 10 in the memory (the system message is one of them), and the new question.", "11 messages", sent + " messages");
                return;
            }
            R.pass("window_memory", "Setu remembers the conversation, and the window keeps it from growing forever.");
        });
    }

    @Test
    void memoryPerPassenger() {
        R.task("memory_per_passenger", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("Noted.");
            // Three passengers whom nobody has met before: the memories may live in files, as the lesson shows, and Meera's file is full already.
            String run = "-" + System.nanoTime(), ravi = "ravi" + run, asha = "asha" + run, meera = "meera" + run;
            PassengerDesk desk;
            try {
                desk = Memories.desk(model());
                desk.chat(ravi, "I lost my umbrella.");
                desk.chat(asha, "I want two seats.");
                desk.chat(ravi, "What did I lose?");
            } catch (RuntimeException e) {
                R.fail("memory_per_passenger", "The desk could not answer: " + R.firstLine(e)
                        + ". A method with @MemoryId needs a chatMemoryProvider on the builder: a function from a passenger's id to that passenger's memory.");
                return;
            }
            List<String> users = FakeOpenAi.texts(FAKE.chat(-1), "user");
            if (!users.contains("I lost my umbrella.")) {
                R.fail("memory_per_passenger", "Ravi's second question was sent without his first: give the builder a chatMemoryProvider, so each passenger has a memory. (If it has one: build the service once, before the first question, and not again for each question.)", "[I lost my umbrella., What did I lose?]", users.toString());
                return;
            }
            if (users.contains("I want two seats.")) {
                R.fail("memory_per_passenger", "Ravi's request contains Asha's message: the memories are shared. The provider must make a separate memory for each id.", "[I lost my umbrella., What did I lose?]", users.toString());
                return;
            }
            // A third passenger: not only Ravi has a memory of his own.
            desk.chat(meera, "What did I lose?");
            users = FakeOpenAi.texts(FAKE.chat(-1), "user");
            if (!users.equals(List.of("What did I lose?"))) {
                R.fail("memory_per_passenger", "Ravi has a memory of his own, but Meera's first question was sent together with another passenger's message. Every id needs a memory of its own, also one that you have never seen before.", "[What did I lose?]", users.toString());
                return;
            }
            for (int i = 0; i < 12; i++) desk.chat(ravi, "Message " + i);
            int sent = FAKE.chat(-1).path("messages").size();
            if (sent != 11) {
                R.fail("memory_per_passenger", "Each passenger has a memory, but its size is not 10 messages: after 14 questions Ravi's request had " + sent
                        + ". With a window of 10 it has 11: the 10 in the memory (the system message is one of them), and the new question.", "11 messages", sent + " messages");
                return;
            }
            R.pass("memory_per_passenger", "One AI Service, a separate conversation per passenger, chosen by @MemoryId.");
        });
    }
}
