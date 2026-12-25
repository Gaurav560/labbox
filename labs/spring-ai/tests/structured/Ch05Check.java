package com.atlas.check;

import java.util.List;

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

    /** The learner's own words in the user message: without the instructions and the schema that Spring AI adds behind them. */
    static String own(JsonNode request) {
        return asked(request).split("Your response should be in JSON", 2)[0].strip();
    }

    /** A placeholder such as {minutes} that nobody filled: the text went to the model as it stands. Null if there is none. */
    static String unfilled(String own) {
        var m = java.util.regex.Pattern.compile("\\{([A-Za-z_]\\w*)}").matcher(own);
        return m.find() ? m.group(1) : null;
    }

    /** What both tasks need: one request, with the visitor's value in its user message. Says what is wrong, or returns the request. */
    JsonNode request(String task, String path, String name, String value, String wanted, String body) throws Exception {
        if (AI.chatRequests.isEmpty()) {
            if (problem != null) throw problem;
            R.fail(task, "GET " + path + " never called the model.", wanted, body);
            return null;
        }
        JsonNode request = AI.chat(-1);
        String own = own(request), missing = unfilled(own);
        if (missing != null) {
            R.fail(task, "nobody filled the placeholder {" + missing + "}, so the model read it as it stands. Give the template its value, as you did for {age} in chapter 2.", "... " + value + " ...", own);
            return null;
        }
        if (!own.contains(value)) {
            String system = String.join(" ", FakeOpenAi.texts(request, "system"));
            if (system.contains(value)) R.fail(task, "your request stands in the system message. There it takes the place of Atlas's own rules, which the constructor sets. What the visitor wants belongs in the user message.", "... " + value + " ... in the user message", own);
            else R.fail(task, "for " + path + "?" + name + "=" + value + " the request should say " + value + ". Take it from the parameter " + name + ".", "... " + value + " ...", own);
            return null;
        }
        if (AI.chatRequests.size() > 1) {
            R.fail(task, "the model was asked " + AI.chatRequests.size() + " times for one visitor, and every call costs money. Keep the answer of one call in a variable if you need it twice.", "1 call", AI.chatRequests.size() + " calls");
            return null;
        }
        return request;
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

    /** An answer in the wanted shape, whatever its fields are called: every list holds these names. */
    static Object fill(JsonNode schema, String text, List<String> names) {
        return switch (schema.path("type").asString("string")) {
            case "object" -> {
                var o = new java.util.LinkedHashMap<String, Object>();
                for (var p : schema.path("properties").properties()) o.put(p.getKey(), fill(p.getValue(), text, names));
                yield o;
            }
            case "array" -> names.stream().map(n -> fill(schema.path("items"), n, names)).toList();
            case "integer", "number" -> 3;
            case "boolean" -> true;
            default -> text;
        };
    }

    /** A tour of this many minutes: two stops of the real museum. */
    static String plan(int minutes) {
        return "{\"title\":\"A tour of " + minutes + " minutes\",\"stops\":[{\"gallery\":\"Space Gallery\",\"minutes\":" + (minutes - 20) + "},{\"gallery\":\"Motion Gallery\",\"minutes\":20}]}";
    }

    @Test
    void tourPlan() {
        R.task("tour_plan", () -> {
            for (int minutes : new int[]{60, 45}) {
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(plan(minutes));
                String body = call("/tour?minutes=" + minutes);
                JsonNode request = request("tour_plan", "/tour", "minutes", "" + minutes, "a TourPlan", body);
                if (request == null) return;
                String shape = asked(request) + request.path("response_format");  // the schema stands in the prompt, or in its own field with useProviderStructuredOutput()
                if (!shape.contains("\"gallery\"") || !shape.contains("\"stops\"")) {
                    R.fail("tour_plan", "the model was not told the shape to answer in. End the chain with entity(...) instead of content(): Spring AI then adds a JSON schema of your record to the request.");
                    return;
                }
                if (problem != null) throw problem;
                if (!JSON.readTree(plan(minutes)).equals(JSON.readTree(body))) {
                    R.fail("tour_plan", "the model gave a plan, but /tour gave back something else.", plan(minutes), body);
                    return;
                }
            }
            R.pass("tour_plan", "The model's JSON became a TourPlan record, and Spring sent it back as JSON: data, not prose.");
        });
    }

    /** Three of them, as a word or as a digit. But not "30 exhibits", and not "names of at most three words". */
    static final java.util.regex.Pattern THREE = java.util.regex.Pattern.compile("(?<![\\d-])\\b(three|3|trio)\\b(?! ?(-|to|or) ?\\d)(?! (\\w+ )?(words?|sentences?|letters?|lines?|minutes?)\\b)");

    @Test
    void exhibitList() {
        R.task("exhibit_list", () -> {
            var museum = new java.util.LinkedHashMap<String, List<String>>();
            museum.put("space", List.of("planetarium dome", "Chandrayaan-3 lander", "Mangalyaan orbiter"));
            museum.put("dinosaurs", List.of("Rajasaurus skull"));  // the museum has only one: the lesson's own third try
            for (var visitor : museum.entrySet()) {
                String interest = visitor.getKey();
                List<String> names = visitor.getValue();
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(JSON.writeValueAsString(fill(schema(JSON.readTree(b)), names.get(0), names)));
                String body = call("/suggest?interest=" + interest);
                JsonNode request = request("exhibit_list", "/suggest", "interest", interest, "the names of three exhibits", body);
                if (request == null) return;
                String all = (asked(request) + request.path("response_format")).toLowerCase();  // the number may also stand in the description of a field
                if (!THREE.matcher(all).find()) {
                    R.fail("exhibit_list", "the request does not say how many exhibits you want. Ask for three.", "... three ...", own(request));
                    return;
                }
                JsonNode shape = schema(request);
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
                if (problem != null && names.size() < 3) {
                    Throwable root = problem;
                    while (root.getCause() != null) root = root.getCause();
                    R.fail("exhibit_list", "the model knew only one exhibit for " + interest + ", and your code stopped with " + root.getClass().getSimpleName() + ". It has to work with fewer than three names, too.", JSON.writeValueAsString(names), String.valueOf(root.getMessage()));
                    return;
                }
                if (problem != null) throw problem;
                JsonNode r = JSON.readTree(body);
                if (r.isObject()) {
                    R.fail("exhibit_list", "/suggest gave back the record around the list. The website wants the list alone: take it out of the record at the end of the chain.", JSON.writeValueAsString(names), body);
                    return;
                }
                if (!r.equals(JSON.valueToTree(names))) {
                    R.fail("exhibit_list", "/suggest should return the names that the model gave, as a JSON list.", JSON.writeValueAsString(names), body);
                    return;
                }
            }
            R.pass("exhibit_list", "The model wrote an object, and your method hands its list to the website: names, ready to be buttons.");
        });
    }
}
