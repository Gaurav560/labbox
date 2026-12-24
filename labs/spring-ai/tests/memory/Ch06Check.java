package com.atlas.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** Chapter 6: session memory per visitor, and a compaction window on it. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch06Check {
    static final FakeOpenAi AI = new FakeOpenAi();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    MockMvc mvc;

    String chat(String visitor, String q) throws Exception {
        return mvc.perform(get("/chat").param("visitor", visitor).param("q", q)).andReturn().getResponse().getContentAsString();
    }

    /** True if the call failed because it did not name a session. */
    static boolean noSessionId(R.Check call) throws Exception {
        try {
            call.run();
            return false;
        } catch (Exception e) {
            for (Throwable t = e; t != null; t = t.getCause()) if (String.valueOf(t.getMessage()).contains("No session ID")) return true;
            throw e;
        }
    }

    /** Every user and assistant text in a request, in order. */
    static java.util.List<String> turns(JsonNode req) {
        java.util.List<String> out = new java.util.ArrayList<>();
        for (JsonNode m : req.path("messages")) {
            String role = m.path("role").asString();
            if (role.equals("user") || role.equals("assistant")) out.add(role + ": " + m.path("content").asString(""));
        }
        return out;
    }

    /** The request that asked this question. (A summary that the learner's compaction asks for is a request of its own.) */
    static JsonNode requestFor(String question) {
        for (int i = AI.chatRequests.size() - 1; i >= 0; i--) {
            var users = FakeOpenAi.texts(AI.chat(i), "user");
            if (!users.isEmpty() && users.get(users.size() - 1).endsWith(question)) return AI.chat(i);
        }
        throw new IllegalStateException("the question '" + question + "' never reached the model");
    }

    /** How many earlier questions of the long conversation a request carries, besides the new one. */
    static long earlier(java.util.List<String> turns) {
        return turns.stream().filter(m -> m.startsWith("user: Question number ")).count() - 1;
    }

    @Test
    void chatMemory() {
        R.task("session_memory", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(b.contains("My name is Ria") && !b.contains("What is my name") ? "Nice to meet you, Ria." : "Your name is Ria.");
            if (noSessionId(() -> chat("ria", "My name is Ria."))) {
                R.fail("session_memory", "the session advisors are there, but this call does not say whose session it is. Name it on the call, before .call(): .advisors(SessionAdvisors.session(...)) with the visitor id.", "a session id on every call", "No session ID found");
                return;
            }
            chat("ria", "What is my name?");
            var t = turns(AI.chat(-1));
            if (!t.contains("user: My name is Ria.") || !t.contains("assistant: Nice to meet you, Ria.")) {
                R.fail("session_memory", "the second message of a visitor did not carry the first one. Add the session advisors to the ChatClient (SessionAdvisors.builder(sessions).build()), and run each call in the visitor's session.", "the earlier question and answer, then the new question", t.toString());
                return;
            }
            AI.script = b -> FakeOpenAi.Reply.text("I do not know your name yet.");
            chat("sam", "What is my name?");
            if (AI.chat(-1).toString().contains("Ria")) {
                R.fail("session_memory", "Sam's request contained Ria's conversation: every visitor needs their own session. The helper method SessionAdvisors.session(...) takes the visitor's id: give it to every prompt.");
                return;
            }
            R.pass("session_memory", "Ria's second question carried her first one, and Sam's carried nothing of hers: one session per visitor.");
        });
    }

    @Test
    void memoryWindow() {
        R.task("memory_window", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("Noted.");
            if (noSessionId(() -> chat("long", "Question number 1"))) {
                R.fail("memory_window", "this call does not say whose session it is, so there is no conversation to shorten yet. Do the session_memory task first.");
                return;
            }
            for (int i = 2; i <= 9; i++) chat("long", "Question number " + i);
            var ninth = turns(requestFor("Question number 9"));
            Thread.sleep(1000);  // with asyncCompaction(true) the view is cut a moment after the answer
            chat("long", "Question number 10");
            var t = turns(requestFor("Question number 10"));
            if (!t.contains("user: Question number 9")) {
                R.fail("memory_window", "the conversation is not remembered yet, so there is no window to check. Do the session_memory task first.", "earlier questions in the request", t.toString());
                return;
            }
            if (t.contains("user: Question number 1")) {
                R.fail("memory_window", "after ten questions, the request still carries the oldest ones. Give the session advisors a compaction: a TurnCountTrigger of 8 and a window of the last 4 turns.", "the last 4 turns, plus the new question", t.size() + " messages, starting with " + t.get(0));
                return;
            }
            if (earlier(ninth) < 8) {
                R.fail("memory_window", "the conversation was cut too early. With 8 turns it is still short enough: the trigger fires only when there are more than 8.", "the ninth question carries all 8 turns before it", "it carried " + earlier(ninth));
                return;
            }
            if (earlier(t) != 4) {
                R.fail("memory_window", "the conversation was cut at the right moment, but the window keeps another number of turns. Keep the last 4.", "the last 4 turns, plus the new question", earlier(t) + " turns, plus the new question");
                return;
            }
            R.pass("memory_window", "After ten questions, only the last four turns travel with the request (" + t.size() + " messages" + (t.size() > 9 ? ", with your summary in front" : "") + "): a long conversation stops getting dearer.");
        });
    }
}
