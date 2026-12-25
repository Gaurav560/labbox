package com.atlas.check;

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
    /** Words that stand in rules ("Answer in ...", "Help only with ...", "Never invent ..."), and not in a bare "You are Atlas, the guide of ...". */
    static final Pattern RULE = Pattern.compile("\\b(answer|reply|respond|say|tell|speak|talk|write|explain|use|keep|stay|be|help only|only|never|not|no|don.?t|cannot|can.?t|decline|refuse|reject|avoid|invent|admit|must|should|always|if|sentences?|words?|short|brief|concise)\\b");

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
            if (!RULE.matcher(s).find() && s.split("\\s+").length < 30) {
                R.fail("system_prompt", "the system prompt says who Atlas is and where it works, but it gives no rules yet. Add them: how to answer, what to help with, what to do with other requests, and what never to invent.", "the identity, and then the rules", String.join(" ", systems));
                return;
            }
            R.pass("system_prompt", "Every conversation now starts with Atlas's own rules, in a system message the visitor cannot see.");
        });
    }

    /** "a visitor who is Foucault pendulum years old", "the exhibit 9": no right sentence reads like this. */
    static final Pattern EXCHANGED = Pattern.compile("Foucault pendulum\\W{0,3}(-?year|yr)|\\bexhibit:?\\s+\\W?9\\b", Pattern.CASE_INSENSITIVE);

    @Test
    void promptTemplate() {
        R.task("prompt_template", () -> {
            AI.reset();
            String body = mvc.perform(get("/explain").param("exhibit", "Foucault pendulum").param("age", "9")).andReturn().getResponse().getContentAsString();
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
            if (!u.contains("Foucault pendulum") || !u.contains("9")) {
                R.fail("prompt_template", "the user message should name the exhibit and the visitor's age.", "... Foucault pendulum ... 9 ...", u);
                return;
            }
            if (EXCHANGED.matcher(u).find()) {
                R.fail("prompt_template", "the two values look exchanged: the age stands where the exhibit belongs. Compare each .param(name, value) with its placeholder.", "... Foucault pendulum ... 9 years old", u);
                return;
            }
            if (FakeOpenAi.texts(AI.chat(-1), "system").isEmpty()) {
                R.fail("prompt_template", "the explanation was asked without Atlas's system prompt. Keep defaultSystem on the ChatClient so every request gets it.");
                return;
            }
            R.pass("prompt_template", "The template filled in the exhibit and the age; the system prompt came along by itself.");
        });
    }
}
