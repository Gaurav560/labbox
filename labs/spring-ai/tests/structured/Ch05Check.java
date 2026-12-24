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

    /** Every user message of a request, in one text. */
    static String asked(JsonNode request) {
        return String.join(" ", FakeOpenAi.texts(request, "user"));
    }

    /** A placeholder such as {minutes} that nobody filled: the text went to the model as it stands. Null if there is none. */
    static String unfilled(String asked) {
        var m = java.util.regex.Pattern.compile("\\{([A-Za-z_]\\w*)}").matcher(asked.split("Your response should be in JSON", 2)[0]);
        return m.find() ? m.group(1) : null;
    }

    /** The JSON schema the request asks for: in the user message, or in a field of its own with useProviderStructuredOutput(). */
    static JsonNode schema(JsonNode request) {
        JsonNode own = request.path("response_format").path("json_schema").path("schema");
        if (own.isObject()) return own;
        String u = asked(request);
        int from = u.lastIndexOf("```{"), to = u.lastIndexOf("}```");
        try {
            return from >= 0 && to > from ? JSON.readTree(u.substring(from + 3, to + 1)) : JSON.createObjectNode();
        } catch (RuntimeException e) {
            return JSON.createObjectNode();
        }
    }

    static final java.util.List<String> THREE = java.util.List.of("Planetarium dome", "Mars rover model", "Moon rock");

    /** An answer in the wanted shape, whatever its fields are called: every list holds the three names. */
    static Object fill(JsonNode schema, String text) {
        return switch (schema.path("type").asString("string")) {
            case "object" -> {
                var o = new java.util.LinkedHashMap<String, Object>();
                for (var p : schema.path("properties").properties()) o.put(p.getKey(), fill(p.getValue(), text));
                yield o;
            }
            case "array" -> THREE.stream().map(n -> fill(schema.path("items"), n)).toList();
            case "integer", "number" -> 3;
            case "boolean" -> true;
            default -> text;
        };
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
            String u = asked(AI.chat(-1));
            if (unfilled(u) != null) {
                R.fail("tour_plan", "nobody filled the placeholder {" + unfilled(u) + "}, so the model read it as it stands. Give the template its value with .param(name, value), as in chapter 2.", "... 60 minutes ...", u.lines().findFirst().orElse(""));
                return;
            }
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
            AI.script = b -> FakeOpenAi.Reply.text(JSON.writeValueAsString(fill(schema(JSON.readTree(b)), THREE.get(0))));
            String body = call("/suggest?interest=space");
            if (AI.chatRequests.isEmpty()) {
                if (problem != null) throw problem;
                R.fail("exhibit_list", "GET /suggest never called the model.", "three names", body);
                return;
            }
            String u = asked(AI.chat(-1));
            if (unfilled(u) != null) {
                R.fail("exhibit_list", "nobody filled the placeholder {" + unfilled(u) + "}, so the model read it as it stands. Give the template its value with .param(name, value), as in chapter 2.", "... space ...", u.lines().findFirst().orElse(""));
                return;
            }
            if (!u.contains("space")) {
                R.fail("exhibit_list", "the request should mention the visitor's interest.", "... space ...", u);
                return;
            }
            if (!u.contains("three") && !u.contains("Three") && !u.contains("3")) {
                R.fail("exhibit_list", "the request does not say how many exhibits you want. Ask for three.", "... three exhibits ...", u.lines().findFirst().orElse(""));
                return;
            }
            JsonNode shape = schema(AI.chat(-1));
            if (shape.isEmpty()) {
                R.fail("exhibit_list", "the model was not told the shape to answer in. End the chain with entity(...) instead of content(), and give it the record around the list: Spring AI then adds the record's JSON schema to the request.");
                return;
            }
            if (shape.path("type").asString("").equals("array")) {
                R.fail("exhibit_list", "the request asks the model for a bare list. Ask for an object with a named list: give entity(...) the record Suggestions, and take its list out at the end.", "a JSON object that holds the list", "a JSON array");
                return;
            }
            if (!shape.path("properties").toString().contains("\"array\"")) {
                R.fail("exhibit_list", "the shape that you asked for has no list in it. Give entity(...) the record Suggestions: it holds the list of names.", "a JSON object that holds a list", shape.path("properties").propertyNames().toString());
                return;
            }
            if (problem != null) throw problem;
            JsonNode r = JSON.readTree(body);
            if (!r.isArray() || r.size() != 3 || !"Moon rock".equals(r.get(2).asString(""))) {
                R.fail("exhibit_list", "/suggest should return the model's three names as a JSON list.", "[\"Planetarium dome\", \"Mars rover model\", \"Moon rock\"]", body);
                return;
            }
            R.pass("exhibit_list", "The model wrote an object, and your method hands its list to the website: three names, ready to be buttons.");
        });
    }
}
