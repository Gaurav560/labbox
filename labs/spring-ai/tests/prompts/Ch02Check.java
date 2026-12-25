package com.atlas.check;

import java.util.List;
import java.util.regex.Pattern;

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

/** Chapter 2: the system prompt, and a prompt template. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch02Check {
    /** What a guide has to be told besides who it is. Every part can be said in many ways: one word of its kind is enough. */
    static final java.util.Map<String, Pattern> PARTS = new java.util.LinkedHashMap<>();
    static {
        PARTS.put("how to answer (how long, in which words)", words("sentences?|words?|short|shortly|brief|briefly|concise|simple|simply|plain|easy|clear|clearly|long|length|lines?|language|tone|style|voice|child|children|kids?|year.old|teacher|paragraphs?|characters|crisp|friendly|warm|warmly|cheerful|cheerfully|polite|politely|kind|kindly|formal|informal|funny|humou?r|quick|quickly"));
        PARTS.put("what to do with every other request", words("other|others|else|otherwise|only|nothing|decline|refuse|reject|ignore|outside|off.topic|unrelated|irrelevant|stick|rest|remaining|different|beyond|except|turn down|just|exclusively|solely|limit|sorry|apologi[sz]e|instead|poems?|homework|politics|sports?|not (your|my|our) (job|task|topic)|(cannot|can.?t) help"));
        PARTS.put("what never to make up, and what to say when it does not know", words("never|not|no|don.?t|cannot|can.?t|won.?t|invent|invented|guess|made up|make up|unsure|sure|know|unknown|admit|honest|honestly|avoid|without|truth|truthful|missing|certain"));
    }

    static Pattern words(String any) {
        return Pattern.compile("\\b(" + any + ")\\b");
    }

    /** Is this prompt written in English? In another language the check only looks at its length. */
    static boolean english(String s) {
        return List.of("the", "you", "are", "is", "of", "and", "in", "to", "a", "at").stream().filter(w -> words(w).matcher(s).find()).count() >= 3 || s.startsWith("#");
    }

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

    @Test
    void systemPrompt() {
        R.task("system_prompt", () -> {
            AI.reset();
            call("/ask?q=Is the museum open today?");
            var systems = FakeOpenAi.texts(AI.chat(-1), "system");
            if (systems.isEmpty()) {
                R.fail("system_prompt", "requests have no system message yet. Give the ChatClient a default one with builder.defaultSystem(...) before build().");
                return;
            }
            String s = String.join(" ", systems).toLowerCase();
            if (!s.contains("atlas") || !s.contains("deccan science museum")) {
                R.fail("system_prompt", "the system prompt should say who the model is (Atlas) and where (the Deccan Science Museum).", "Atlas ... Deccan Science Museum ...", String.join(" ", systems));
                return;
            }
            if (s.contains("is the museum open today")) {
                R.fail("system_prompt", "the visitor's question ended up inside the system prompt. Keep it in the user message: the system prompt is your rules, the user message is theirs.");
                return;
            }
            int length = s.strip().split("\\s+").length;
            List<String> missing = english(s) ? length >= 60 ? List.of() : PARTS.entrySet().stream().filter(e -> !e.getValue().matcher(s).find()).map(java.util.Map.Entry::getKey).toList()
                    : length >= 20 ? List.of() : List.of("the rules");
            long rules = java.util.Arrays.stream(s.split("[.!?;:\\n]+")).filter(x -> x.strip().split("\\s+").length > 1).count();  // one rule is one sentence, more or less
            boolean inOtherWords = missing.size() == 1 && rules >= 4 && length >= 25;
            if (!missing.isEmpty() && !inOtherWords) {
                R.fail("system_prompt", "the system prompt says who Atlas is and where it works. It does not say yet: " + String.join("; ", missing) + ". The table of the lesson has an example for each part.", "identity, style, what is allowed, what to do otherwise, hard limits", String.join(" ", systems));
                return;
            }
            R.pass("system_prompt", "Every conversation now starts with Atlas's own rules, in a system message the visitor cannot see." + (inOtherWords
                    ? " One thing to look at: Check did not find in it " + missing.get(0) + ". If your prompt says that in words of its own, all is well." : ""));
        });
    }

    @Test
    void promptTemplate() {
        R.task("prompt_template", () -> {
            AI.reset();
            call("/ask?q=Hello");
            String rules = AI.chatRequests.isEmpty() ? "" : String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            for (String[] visitor : new String[][]{{"Solar tree", "41"}, {"Camera obscura", "6"}}) {
                String exhibit = visitor[0], age = visitor[1], says = "Here is how the " + exhibit + " works.";
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(says);
                String body = mvc.perform(get("/explain").param("exhibit", exhibit).param("age", age)).andReturn().getResponse().getContentAsString();
                if (AI.chatRequests.isEmpty()) {
                    R.fail("prompt_template", "GET /explain never called the model.", "a call with the exhibit and the age", body);
                    return;
                }
                var users = FakeOpenAi.texts(AI.chat(-1), "user");
                String u = users.isEmpty() ? "" : users.get(users.size() - 1);
                if (u.contains("{") || u.contains("}")) {
                    R.fail("prompt_template", "a placeholder was sent to the model unfilled. Every {name} in the template needs a .param(\"name\", value).", "the exhibit and the age filled in", u);
                    return;
                }
                if (!u.contains(exhibit) || !Pattern.compile("\\b" + age + "\\b").matcher(u).find()) {
                    R.fail("prompt_template", "for the exhibit " + exhibit + " and the age " + age + ", the user message should name both. They come from the two parameters of the method.", "... " + exhibit + " ... " + age + " ...", u.isEmpty() ? "no user message" : u);
                    return;
                }
                // "a visitor who is Solar tree years old", "the exhibit 41": no right sentence reads like this.
                if (Pattern.compile(exhibit + "\\W{0,3}(-?year|yr)|\\bexhibit:?\\s+\\W?" + age + "\\b", Pattern.CASE_INSENSITIVE).matcher(u).find()) {
                    R.fail("prompt_template", "the two values look exchanged: the age stands where the exhibit belongs. Compare each .param(name, value) with its placeholder.", "... " + exhibit + " ... " + age + " years old", u);
                    return;
                }
                if (AI.chatRequests.size() > 1) {
                    R.fail("prompt_template", "the model was asked " + AI.chatRequests.size() + " times for one explanation, and every call costs money. One template holds everything: send it once.", "1 call", AI.chatRequests.size() + " calls");
                    return;
                }
                String system = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
                if (!system.equals(rules)) {
                    R.fail("prompt_template", system.isEmpty() ? "the explanation was asked without Atlas's system prompt. Use the ChatClient in the field chat: its default comes along with every request."
                            : "this request has a system message of its own, and it took the place of Atlas's rules. Leave .system(...) out: the default comes along by itself.", rules.isEmpty() ? "no system message" : rules.lines().findFirst().orElse("") + " ...", system);
                    return;
                }
                if (!says.equals(body)) {
                    R.fail("prompt_template", "the model gave an explanation, but /explain gave back something else. Return the text of its answer.", says, body);
                    return;
                }
            }
            R.pass("prompt_template", rules.isEmpty() ? "The template filled in the exhibit and the age. As soon as the system prompt stands on the builder, it comes along by itself."
                    : "The template filled in the exhibit and the age; the system prompt came along by itself.");
        });
    }
}
