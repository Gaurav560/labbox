package com.atlas.check;

import java.util.ArrayList;
import java.util.List;

import com.atlas.MeterController;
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
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** Chapter 18: tokens and cost of each answer, and the AI metrics Spring AI records. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch18Check {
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

    String call(String path, String... params) throws Exception {
        var req = get(path);
        for (int i = 0; i + 1 < params.length; i += 2) req = req.param(params[i], params[i + 1]);
        return mvc.perform(req).andReturn().getResponse().getContentAsString();
    }

    /** All the text of the messages with this role in a request, whether plain or in parts. */
    static String text(JsonNode request, String role) {
        StringBuilder b = new StringBuilder();
        for (JsonNode m : request.path("messages")) {
            if (!role.equals(m.path("role").asString())) continue;
            JsonNode c = m.path("content");
            if (c.isArray()) {
                for (JsonNode p : c) b.append(p.path("text").asString("")).append(" ");
            } else {
                b.append(c.asString("")).append(" ");
            }
        }
        return b.toString();
    }

    static String cut(String s) {
        return s.length() > 160 ? s.substring(0, 160) + "..." : s;
    }

    /** A price as it stands in the learner's own class. (Files from before December 2026 hold the prices of an older model.) */
    static double price(String constant, double otherwise) {
        try {
            var field = MeterController.class.getDeclaredField(constant);
            field.setAccessible(true);
            return ((Number) field.get(null)).doubleValue();
        } catch (ReflectiveOperationException | RuntimeException e) {
            return otherwise;
        }
    }

    static String dollars(double cost) {
        return new java.math.BigDecimal(cost).setScale(8, java.math.RoundingMode.HALF_UP).stripTrailingZeros().toPlainString();
    }

    @Test
    void tokenUsage() {
        R.task("answer_cost", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("Open from 10:00 to 18:00.");
            String q = "Is the museum open on a public holiday?";
            JsonNode r = JSON.readTree(call("/ask/metered", "q", q));
            if (!AI.chatRequests.isEmpty()) {
                String user = text(AI.chat(-1), "user").strip(), system = text(AI.chat(-1), "system");
                if (!user.contains(q)) {
                    R.fail("answer_cost", "the model was asked something else than the visitor's question. It is in the parameter q.", q, user);
                    return;
                }
                if (!system.contains("You are Atlas")) {
                    R.fail("answer_cost", "the request went out without Atlas's rules. A .system(...) in the chain takes the place of the default: leave it out.", "You are Atlas, ...", system.isBlank() ? "no system message" : cut(system));
                    return;
                }
            }
            if (!"Open from 10:00 to 18:00.".equals(r.path("answer").asString(""))) {
                R.fail("answer_cost", "answer should hold the model's text.", "Open from 10:00 to 18:00.", cut(r.toString()));
                return;
            }
            int in = r.path("promptTokens").asInt(), out = r.path("completionTokens").asInt();
            if (in == 8 && out == 42) {
                R.fail("answer_cost", "the two counts are swapped. Prompt tokens are what the model read, completion tokens what it wrote.", "promptTokens 42, completionTokens 8", cut(r.toString()));
                return;
            }
            if (in != 42 || out != 8) {
                R.fail("answer_cost", "both counts should come from the usage in the metadata of the response.", "promptTokens 42, completionTokens 8", cut(r.toString()));
                return;
            }
            if (AI.chatRequests.size() != 1) {
                R.fail("answer_cost", "one question called the model " + AI.chatRequests.size() + " times, and every call is paid for. Take the text and the usage from the same response.");
                return;
            }
            double inPrice = price("INPUT_PER_MILLION", 0.10), outPrice = price("OUTPUT_PER_MILLION", 0.50);
            double expected = (42 * inPrice + 8 * outPrice) / 1_000_000, cost = r.path("costUsd").asDouble();
            if (Math.abs(cost - expected) > 1e-9) {
                if (cost == 0) {
                    R.fail("answer_cost", "costUsd is 0. With two whole numbers Java cuts off everything after the point: 42 / 1_000_000 is 0. Multiply by the price first. (Rounding to a few decimals gives 0 too: one answer costs far less than a cent.)", dollars(expected), "0");
                } else if (Math.abs(cost - (42 * outPrice + 8 * inPrice) / 1_000_000) < 1e-9) {
                    R.fail("answer_cost", "the two prices are swapped: the tokens in have the lower price.", dollars(expected), dollars(cost));
                } else {
                    R.fail("answer_cost", "the cost is the price of the tokens in plus the price of the tokens out. Both prices are for a million tokens.", dollars(expected), dollars(cost));
                }
                return;
            }
            String old = inPrice == 0.15 && outPrice == 0.60 ? " (Your file still has the prices of the older model gpt-4o-mini. For gpt-6-luna they are 0.10 and 0.50.)" : "";
            R.pass("answer_cost", "Every answer now carries its meter. Our test answer: 42 tokens in, 8 out, " + dollars(expected) + " dollars." + old);
        });
    }

    @Test
    void aiMetrics() {
        R.task("ai_metrics", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("Hello!");
            call("/ask", "q", "Hello");
            var res = mvc.perform(get("/actuator/metrics/gen_ai.client.token.usage")).andReturn().getResponse();
            if (res.getStatus() == 404) {
                R.fail("ai_metrics", "/actuator/metrics answers 404: this endpoint is not open to the web yet. Compare the name of the property with the lesson letter by letter (endpoints, with an s).");
                return;
            }
            String body = res.getContentAsString();
            if (res.getStatus() != 200 || !body.contains("measurements")) {
                R.fail("ai_metrics", "the token metric should be readable after one call.", "200 with measurements", res.getStatus() + " " + cut(body));
                return;
            }
            if (mvc.perform(get("/actuator/health")).andReturn().getResponse().getStatus() != 200) {
                R.fail("ai_metrics", "metrics is open, but health is closed now. The property lists every endpoint that should be open, with commas between them.");
                return;
            }
            // Every open endpoint stands on the page /actuator. A few are asked for by name as well, in case that page is switched off.
            var open = new java.util.TreeSet<String>();
            var index = mvc.perform(get("/actuator")).andReturn().getResponse();
            if (index.getStatus() == 200) for (String link : JSON.readTree(index.getContentAsString()).path("_links").propertyNames()) open.add(link.split("-")[0]);
            for (String name : new String[]{"beans", "env", "info", "loggers", "mappings", "configprops", "conditions"}) if (mvc.perform(get("/actuator/" + name)).andReturn().getResponse().getStatus() == 200) open.add(name);
            open.removeAll(java.util.List.of("self", "health", "metrics"));
            if (!open.isEmpty()) {
                R.fail("ai_metrics", "more endpoints are open than the task asks for: " + String.join(", ", open) + ". Each of them tells strangers something about your app" + (open.contains("beans") || open.contains("env") ? ", for example how it is built and set up" : "") + ". Open only health and metrics.", "health, metrics", "health, metrics, " + String.join(", ", open));
                return;
            }
            R.pass("ai_metrics", "Spring AI counts every token it sends and receives: gen_ai.client.token.usage is live on /actuator/metrics.");
        });
    }
}
