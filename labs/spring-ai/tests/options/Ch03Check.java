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

/** Chapter 3: options, and token usage. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch03Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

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

    String call(String url) throws Exception {
        return mvc.perform(get(url)).andReturn().getResponse().getContentAsString();
    }

    static final String QUESTION = "What is a pulsar?", TEXT = "A pulsar is a spinning dead star.";

    /** One request with the visitor's own question under Atlas's rules. Says what is wrong with it, or returns true. */
    static boolean asked(String task) {
        JsonNode req = AI.chat(-1);
        String user = String.join(" / ", FakeOpenAi.texts(req, "user")), system = String.join(" ", FakeOpenAi.texts(req, "system"));
        if (!user.equals(QUESTION)) {
            R.fail(task, "the model was asked something else than the visitor's question. It is in the parameter q.", QUESTION, user.isEmpty() ? "no user message" : user);
            return false;
        }
        if (!system.contains("You are Atlas")) {
            R.fail(task, "the request went out without Atlas's rules. A .system(...) in the chain takes the place of the default from the constructor: leave it out.", "You are Atlas, ...", system.isEmpty() ? "no system message" : system);
            return false;
        }
        return true;
    }

    @Test
    void chatOptions() {
        R.task("chat_options", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(TEXT);
            String body = call("/ask?q=" + QUESTION);
            if (AI.chatRequests.isEmpty()) {
                R.fail("chat_options", "GET /ask no longer calls the model.", "a request with two options", body);
                return;
            }
            if (!asked("chat_options")) return;
            JsonNode req = AI.chat(-1);
            double t = req.path("temperature").asDouble(-1);
            int max = req.has("max_tokens") ? req.path("max_tokens").asInt() : req.path("max_completion_tokens").asInt(-1);
            if (Math.abs(t - 0.2) > 1e-9) {
                R.fail("chat_options", "the request's temperature is not 0.2. Give this one prompt its own OpenAiChatOptions, with a temperature.", "0.2", t < 0 ? "not set" : String.valueOf(t));
                return;
            }
            if (max != 300) {
                R.fail("chat_options", "the answer's length is not capped at 300 tokens. The same options builder has maxTokens(...).", "300", max < 0 ? "not set" : String.valueOf(max));
                return;
            }
            if (AI.chatRequests.size() > 1) {
                R.fail("chat_options", "one question called the model " + AI.chatRequests.size() + " times, and you pay for every call. The options belong on the call that is there already.", "1 call to the model", AI.chatRequests.size() + " calls");
                return;
            }
            if (!TEXT.equals(body)) {
                R.fail("chat_options", "the options are right, but /ask no longer returns the text of the model's answer.", TEXT, body);
                return;
            }
            R.pass("chat_options", "Steady (temperature 0.2) and short (300 tokens at most): every /ask now costs a known maximum.");
        });
    }

    @Test
    void tokenUsage() {
        R.task("token_usage", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(TEXT);
            String body = call("/ask/costed?q=" + QUESTION);
            if (AI.chatRequests.isEmpty()) {
                R.fail("token_usage", "GET /ask/costed never called the model.", "an answer with its token counts", body);
                return;
            }
            if (!asked("token_usage")) return;
            JsonNode r = JSON.readTree(body);
            if (!"A pulsar is a spinning dead star.".equals(r.path("answer").asString(""))) {
                R.fail("token_usage", "the answer field should hold the model's text: response.getResult().getOutput().getText().", "A pulsar is a spinning dead star.", r.path("answer").asString(""));
                return;
            }
            int p = r.path("promptTokens").asInt(), c = r.path("completionTokens").asInt(), t = r.path("totalTokens").asInt();
            if (p == 8 && c == 42) {
                R.fail("token_usage", "the two counts are swapped. Prompt tokens are what you sent to the model, completion tokens are what it wrote.", "42, 8, 50", p + ", " + c + ", " + t);
                return;
            }
            if (p != 42 || c != 8 || t != 50) {
                R.fail("token_usage", p == 42 && c == 8 ? "tokens in and out are right, the total is not: it is both together."
                        : "these are not the numbers on the receipt of this answer. The response has them in its metadata, under usage: first what you sent, then what the model wrote, then both.", "42, 8, 50", p + ", " + c + ", " + t);
                return;
            }
            if (AI.chatRequests.size() != 1) {
                R.fail("token_usage", "one question called the model " + AI.chatRequests.size() + " times. Then the tokens belong to another answer than the text, and you pay for both. Take the text and the counts from one and the same ChatResponse.", "1 call to the model", AI.chatRequests.size() + " calls");
                return;
            }
            R.pass("token_usage", "42 tokens in, 8 out, 50 in all: now Atlas can tell you what every answer cost.");
        });
    }
}
