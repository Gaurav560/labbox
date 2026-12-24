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

/** Chapter 5: structured output into records and lists. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch05Check {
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

    /** What went wrong while the answer was read, if anything did: the request can still show the reason. */
    Exception problem;

    String call(String url) {
        problem = null;
        try {
            return mvc.perform(get(url)).andReturn().getResponse().getContentAsString();
        } catch (Exception e) {
            problem = e;
            return "";
        }
    }

    @Test
    void tourPlan() {
        R.task("tour_plan", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("{\"title\":\"Space in an hour\",\"stops\":[{\"gallery\":\"Planetarium\",\"minutes\":30},{\"gallery\":\"Mars Yard\",\"minutes\":30}]}");
            String body = call("/tour?minutes=60");
            if (AI.chatRequests.isEmpty()) {
                if (problem != null) throw problem;
                R.fail("tour_plan", "GET /tour never called the model.", "a TourPlan", body);
                return;
            }
            String u = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user"));
            if (!u.contains("60")) {
                R.fail("tour_plan", "the request should say how long the tour may take (60 minutes here).", "... 60 ...", u);
                return;
            }
            String shape = u + AI.chat(-1).path("response_format");  // the schema stands in the prompt, or in its own field with useProviderStructuredOutput()
            if (!shape.contains("\"gallery\"") || !shape.contains("\"stops\"")) {
                R.fail("tour_plan", "the model was not told the shape to answer in. End the chain with entity(...) instead of content(): Spring AI then adds a JSON schema of your record to the request.");
                return;
            }
            if (problem != null) throw problem;
            JsonNode r = JSON.readTree(body);
            if (!"Space in an hour".equals(r.path("title").asString("")) || r.path("stops").size() != 2 || r.path("stops").get(0).path("minutes").asInt() != 30) {
                R.fail("tour_plan", "/tour should return the model's plan as a TourPlan.", "{title, stops: [2 stops]}", body);
                return;
            }
            R.pass("tour_plan", "The model's JSON became a TourPlan record, and Spring sent it back as JSON: data, not prose.");
        });
    }

    @Test
    void exhibitList() {
        R.task("exhibit_list", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("{\"exhibits\":[\"Planetarium dome\",\"Mars rover model\",\"Moon rock\"]}");
            String body = call("/suggest?interest=space");
            if (AI.chatRequests.isEmpty()) {
                if (problem != null) throw problem;
                R.fail("exhibit_list", "GET /suggest never called the model.", "three names", body);
                return;
            }
            String u = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user"));
            if (!u.contains("space")) {
                R.fail("exhibit_list", "the request should mention the visitor's interest.", "... space ...", u);
                return;
            }
            if (!u.contains("three") && !u.contains("Three") && !u.contains("3")) {
                R.fail("exhibit_list", "the request does not say how many exhibits you want. Ask for three.", "... three exhibits ...", u.lines().findFirst().orElse(""));
                return;
            }
            String shape = u + AI.chat(-1).path("response_format");
            if (!shape.contains("\"exhibits\"") || !shape.contains("\"array\"")) {
                R.fail("exhibit_list", "the model was not asked for the Suggestions shape. End the chain with entity(...): Spring AI then adds the JSON schema of the record, with its exhibits list, to the request.");
                return;
            }
            if (problem != null) throw problem;
            JsonNode r = JSON.readTree(body);
            if (!r.isArray() || r.size() != 3 || !"Moon rock".equals(r.get(2).asString(""))) {
                R.fail("exhibit_list", "/suggest should return the model's three names as a JSON list.", "[\"Planetarium dome\", \"Mars rover model\", \"Moon rock\"]", body);
                return;
            }
            R.pass("exhibit_list", "A List<String> straight from the model, ready for the website to show as buttons.");
        });
    }
}
