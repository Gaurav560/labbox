package com.atlas.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.session.SessionService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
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

    @Autowired
    SessionService sessions;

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

    /** The session advisors stand on the ChatClient twice, once for each task: every message is then kept and sent twice. */
    static final String TWICE = "every earlier message stands twice in the request: the session advisors are on the ChatClient two times. One SessionAdvisors builder is enough. It takes the session service, and the compaction too.";

    @Test
    void chatMemory() {
        R.task("session_memory", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(b.contains("My name is Ria") && !b.contains("What is my name") ? "Nice to meet you, Ria." : "Your name is Ria.");
            if (noSessionId(() -> chat("ria", "My name is Ria."))) {
                R.fail("session_memory", "the session advisors are there, but this call does not say whose session it is. The staff helper of the lesson names it on the call, before .call().", "a session id on every call", "No session ID found");
                return;
            }
            chat("ria", "What is my name?");
            var t = turns(AI.chat(-1));
            if (!t.contains("user: My name is Ria.") || !t.contains("assistant: Nice to meet you, Ria.")) {
                R.fail("session_memory", sessions.findById("My name is Ria.") != null
                        ? "your session is named after the question, so every question starts a new one. A session belongs to a visitor: name it after the parameter visitor."
                        : "the second message of a visitor did not carry the first one and its answer. Two things do that together: the session advisors on the ChatClient, and on every call the visitor's session, which is the same one for all their messages.",
                        "the earlier question and answer, then the new question", t.toString());
                return;
            }
            if (t.stream().filter("user: My name is Ria."::equals).count() > 1) {
                R.fail("session_memory", TWICE, "3 messages", t.toString());
                return;
            }
            AI.script = b -> FakeOpenAi.Reply.text("I do not know your name yet.");
            chat("sam", "What is my name?");
            if (AI.chat(-1).toString().contains("Ria")) {
                R.fail("session_memory", "Sam's request contained Ria's conversation: both visitors share one session. Its name has to be another one for each of them: the value of the parameter visitor, not a fixed text.", "[user: What is my name?]", turns(AI.chat(-1)).toString());
                return;
            }
            mvc.perform(delete("/chat/ria"));
            chat("ria", "Do you remember me?");
            if (AI.chat(-1).toString().contains("Nice to meet you")) {
                R.fail("session_memory", "after DELETE /chat/ria, Atlas still remembered what Ria had said, and the next person at the screen could read it. The method forget deletes the session with the visitor's id in the session service of the constructor. So the conversation has to stand there, under exactly this id.", "[user: Do you remember me?]", turns(AI.chat(-1)).toString());
                return;
            }
            R.pass("session_memory", "Ria's second question carried her first one, Sam's carried nothing of hers, and when she left, her session was gone: one session per visitor.");
        });
    }

    @Test
    void memoryWindow() {
        R.task("memory_window", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("Noted.");
            chat0("somebody else", "Hello from me");
            if (noSessionId(() -> chat("long", "Question number 1"))) {
                R.fail("memory_window", "this call does not say whose session it is, so there is no conversation to shorten yet. Do the session_memory task first.");
                return;
            }
            if (turns(requestFor("Question number 1")).contains("user: Hello from me")) {
                R.fail("memory_window", "another visitor's words stand in this conversation, so its turns cannot be counted yet. Do the session_memory task first: every visitor needs a session of their own.", "[user: Question number 1]", turns(requestFor("Question number 1")).toString());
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
            if (t.stream().filter("user: Question number 9"::equals).count() > 1) {
                R.fail("memory_window", TWICE, "every earlier question once", t.toString());
                return;
            }
            if (t.contains("user: Question number 1")) {
                R.fail("memory_window", "nothing was cut: after nine turns, more than 8, the tenth request still carries all of them. The session advisors need a compaction whose trigger fires when there are more than 8 turns, and whose window keeps the last 4.", "the last 4 turns, plus the new question", t.size() + " messages, starting with " + t.get(0));
                return;
            }
            if (earlier(ninth) < 8) {
                R.fail("memory_window", "the conversation was cut too early. With 8 turns it is still short enough: the trigger fires only when there are more than 8.", "the ninth question carries all 8 turns before it", "it carried " + earlier(ninth));
                return;
            }
            if (earlier(t) != 4) {
                R.fail("memory_window", earlier(t) == 8
                        ? "the view still holds 8 turns after the cut. The trigger says when to cut (more than 8 turns), the window what stays (the last 4): are the two numbers swapped?"
                        : "the conversation was cut at the right moment, but the window keeps another number of turns. Keep the last 4.", "the last 4 turns, plus the new question", earlier(t) + (earlier(t) == 1 ? " turn" : " turns") + ", plus the new question");
                return;
            }
            R.pass("memory_window", "After ten questions, only the last four turns travel with the request (" + t.size() + " messages" + (t.size() > 9 ? ", with your summary in front" : "") + "): a long conversation stops getting dearer.");
        });
    }

    /** A call whose failure is not the point here. */
    void chat0(String visitor, String q) {
        try {
            chat(visitor, q);
        } catch (Exception e) {
            // the next call shows the reason
        }
    }
}
