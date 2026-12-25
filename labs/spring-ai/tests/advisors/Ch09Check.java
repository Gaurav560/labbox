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

/** Chapter 9: two advisors of the learner's own. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch09Check {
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

    /** The message of the exception that the learner's code threw, without Spring's wrapping. */
    static String root(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        return String.valueOf(t.getMessage());
    }

    /** The last part of a long system message, for a readable result. */
    static String tail(String s) {
        return s.length() > 160 ? "..." + s.substring(s.length() - 160) : s;
    }

    @Test
    void usageAdvisor() {
        R.task("usage_advisor", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("A comet is a ball of ice and dust.");
            JsonNode before = JSON.readTree(call("/meter"));
            String answer;
            try {
                call("/ask?q=Hello");
                answer = call("/ask?q=What is a comet?");
            } catch (Exception e) {
                String why = root(e);
                if (why.contains("No CallAdvisors")) {
                    R.fail("usage_advisor", "adviseCall calls chain.nextCall(request) twice, and a chain can run only once. Keep the first response in a variable, count, and return that variable.", "one chain.nextCall(request)", why);
                    return;
                }
                if (why.contains("\"chatClientResponse\" is null")) {
                    R.fail("usage_advisor", "adviseCall returned null, so the visitor gets no answer. Return the response that chain.nextCall(request) gave you.", "the response", why);
                    return;
                }
                throw e;
            }
            JsonNode after = JSON.readTree(call("/meter"));
            if (AI.chatRequests.size() != 2) {
                R.fail("usage_advisor", AI.chatRequests.size() < 2
                        ? "the two questions did not both reach the model. An advisor must pass the request on with chain.nextCall(request) and return what comes back."
                        : "two questions became " + AI.chatRequests.size() + " model calls, and each of them costs money. Pass the request on once, keep the response in a variable, count, and return that variable.", "2 model calls", AI.chatRequests.size() + " model calls");
                return;
            }
            if (!"A comet is a ball of ice and dust.".equals(answer)) {
                R.fail("usage_advisor", "the model answered, but the visitor did not get its answer. Return the response that came back from the chain.", "A comet is a ball of ice and dust.", answer);
                return;
            }
            long calls = after.path("calls").asLong() - before.path("calls").asLong();
            long tokens = after.path("tokens").asLong() - before.path("tokens").asLong();
            if (calls != 2 || tokens != 100) {
                R.fail("usage_advisor", "the meter should show 1 more call for each answer, and all of its tokens. (Each pretend answer used 42 tokens in and 8 out, 50 together.)", "2 calls, 100 tokens", calls + (calls == 1 ? " call, " : " calls, ") + tokens + " tokens");
                return;
            }
            R.pass("usage_advisor", "Two calls, 100 tokens, counted by one advisor around every call: no controller had to change.");
        });
    }

    @Test
    void languageAdvisor() {
        R.task("language_advisor", () -> {
            AI.reset();
            call("/ask?q=What is a comet?");
            String without = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            call("/ask?q=What is a comet?&lang=Marathi");
            String withLang = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            if (!withLang.contains("Answer in Marathi")) {
                String user = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user"));
                if (user.contains("Marathi")) R.fail("language_advisor", "the line about the language went into the visitor's message. It is a rule for Atlas, so it belongs in the system message, behind the other rules.", "... Answer in Marathi. in the system message", user);
                else if (withLang.equals(without)) R.fail("language_advisor", "with lang=Marathi the system message went out unchanged. The language stands in the context of the request, under the key LANGUAGE. And a request never changes itself: before() has to give back the changed copy.", "... Answer in Marathi.", tail(withLang));
                else R.fail("language_advisor", "with lang=Marathi the last line of the system message should be \"Answer in Marathi.\", with the language from the context.", "... Answer in Marathi.", tail(withLang));
                return;
            }
            String last = without.strip().lines().reduce((a, b) -> b).orElse("");
            if (last.matches("Answer in \\S+")) {
                R.fail("language_advisor", "without a lang parameter, the system message should stay as it was: when the context has no language, return the request unchanged.", "no line about a language", tail(without));
                return;
            }
            if (!withLang.contains(without.strip())) {
                R.fail("language_advisor", "the language was added, but Atlas's own system prompt was lost. Add to the text of the system message; do not replace it.", "Atlas's rules, then Answer in Marathi.", tail(withLang));
                return;
            }
            if (withLang.split("Answer in Marathi", -1).length > 2) {
                R.fail("language_advisor", "the line about the language stands in the system message more than once. One line is enough, and every word costs tokens in every call.", "one line", tail(withLang));
                return;
            }
            String line = withLang.strip().lines().reduce((a, b) -> b).orElse("").strip();
            if (!line.equals("Answer in Marathi.") && !line.equals("Answer in Marathi")) {
                R.fail("language_advisor", line.endsWith("Answer in Marathi.") || line.endsWith("Answer in Marathi")
                        ? "the words are there, but on the same line as Atlas's last rule. Put a line end (\\n) between the old text and yours."
                        : "the line about the language should stand at the end of the system message, after Atlas's own rules, and on a line of its own.", "Answer in Marathi. as the last line", tail(withLang));
                return;
            }
            call("/ask?q=What is a comet?&lang=Hindi");
            String hindi = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            if (!hindi.contains("Answer in Hindi")) {
                R.fail("language_advisor", "Marathi works, but with lang=Hindi the line should say Hindi. Take the language from the request's context.", "... Answer in Hindi.", tail(hindi));
                return;
            }
            R.pass("language_advisor", "With lang=Marathi the system prompt gained one line; without it, nothing changed. An advisor that edits requests, for every endpoint at once.");
        });
    }
}
