package com.atlas.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** Chapter 1: the first call, and the model alias. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch01Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final String QUESTION = "When is the planetarium show?";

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
    ObjectProvider<ChatClient.Builder> builders;

    String call(String url) throws Exception {
        return mvc.perform(get(url)).andReturn().getResponse().getContentAsString();
    }

    @Test
    void firstCall() {
        R.task("first_call", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("The planetarium show starts at 4 pm.");
            String body;
            try {
                body = call("/ask?q=" + QUESTION);
            } catch (jakarta.servlet.ServletException e) {
                Throwable root = e;
                while (root.getCause() != null) root = root.getCause();
                if (!AI.chatRequests.isEmpty() || !String.valueOf(root.getMessage()).startsWith("`messages` is required")) throw e;
                R.fail("first_call", "the request had no message in it, so there was nothing to send. Put the visitor's question into the chain as the user message, before .call().");
                return;
            }
            if (AI.chatRequests.isEmpty()) {
                R.fail("first_call", "/ask answered without asking the model. Build the chain of the worked example in this method, with the visitor's question in it, and return what it gives. (Spring AI sends nothing before the last link of the chain asks for the text.)", "the model's answer", body);
                return;
            }
            var users = FakeOpenAi.texts(AI.chat(-1), "user");
            if (users.isEmpty()) {
                R.fail("first_call", "the model was called, but the request has no user message. The visitor's question belongs there.", QUESTION, "no user message");
                return;
            }
            if (!users.get(users.size() - 1).equals(QUESTION)) {
                R.fail("first_call", "the model was called, but the user message is not the visitor's question, word for word. The question is in the parameter q.", QUESTION, users.get(users.size() - 1));
                return;
            }
            if (AI.chatRequests.size() > 1) {
                R.fail("first_call", "the model was asked " + AI.chatRequests.size() + " times for one question, and every call costs money. Call it once, and keep the answer in a variable if you need it again.", "1 call", AI.chatRequests.size() + " calls");
                return;
            }
            if (!body.equals("The planetarium show starts at 4 pm.")) {
                R.fail("first_call", "the question reached the model, but /ask gave back something else than the text of its answer.", "The planetarium show starts at 4 pm.", body);
                return;
            }
            R.pass("first_call", "Atlas asked the model and returned its answer: your first AI endpoint.");
        });
    }

    @Test
    void modelAlias() {
        R.task("model_alias", () -> {
            AI.reset();
            try {
                call("/ask?q=Hello");
            } catch (jakarta.servlet.ServletException e) {
                // /ask is the other task: which model the app asks for can be seen without it.
            }
            if (AI.chatRequests.isEmpty()) builders.getObject().build().prompt("Hello").call().content();
            String model = AI.chat(-1).path("model").asString("");
            if (!model.equals("ai-chat")) {
                String why = model.equals("\"ai-chat\"") || model.equals("'ai-chat'") ? "The quotes count as part of the name: leave them out."
                        : model.strip().equals("ai-chat") ? "A space at the end of the line counts as part of the name: take it away."
                        : model.startsWith("ai-chat") ? "Everything behind the = counts as part of the name, a comment too: only the alias may stand there."
                        : "The gateway knows only its aliases: write the one for this course's chat model after spring.ai.openai.chat.model=, and only there. (Of two lines with the same name, the last one counts.)";
                R.fail("model_alias", "the app asks for the model \"" + model + "\". " + why, "ai-chat", "\"" + model + "\"");
                return;
            }
            R.pass("model_alias", "Every request now names ai-chat, the model LabBox gives this course.");
        });
    }
}
