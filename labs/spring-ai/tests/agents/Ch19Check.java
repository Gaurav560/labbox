package com.atlas.check;

import java.util.ArrayList;
import java.util.List;

import com.atlas.AgentController;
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

import java.util.concurrent.atomic.AtomicInteger;

/** Chapter 19: a routing workflow and an evaluator-optimizer loop. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch19Check {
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

    /** The learner's own RULES (they may have sharpened them), or null when the constant is gone. */
    static String rules() {
        try {
            var field = AgentController.class.getDeclaredField("RULES");
            field.setAccessible(true);
            return (String) field.get(null);
        } catch (ReflectiveOperationException | RuntimeException e) {
            return null;
        }
    }

    /** Everything the model read in the i-th call. */
    static String all(int i) {
        JsonNode request = AI.chat(i);
        return text(request, "system") + "\n" + text(request, "user") + "\n" + text(request, "assistant");
    }

    static boolean isReview(String body) {
        return body.contains("You review exhibit labels");
    }

    @Test
    void routeQuestion() {
        R.task("route_question", () -> {
            String[][] cases = {{"VISIT", "Are you open on Sunday?", "front desk"}, {"EXHIBITS", "Why does the pendulum turn?", "science explainer"},
                    {"BOOKING", "Can I get two seats for the 4 o clock show?", "planetarium desk"}};
            for (String[] c : cases) {
                AI.reset();
                AI.script = b -> b.contains("You sort visitor questions") ? FakeOpenAi.Reply.text("{\"desk\": \"" + c[0] + "\"}") : FakeOpenAi.Reply.text("An answer from the desk.");
                JsonNode r = JSON.readTree(call("/agent/route", "q", c[1]));
                if (AI.chatRequests.size() != 2) {
                    R.fail("route_question", "routing takes two calls: the first only chooses the desk (ROUTER), the second answers as that desk.", "2 calls", AI.chatRequests.size() + " calls");
                    return;
                }
                if (!text(AI.chat(0), "system").contains("You sort visitor questions")) {
                    R.fail("route_question", "the first call should use the ROUTER system prompt and return a Routing.");
                    return;
                }
                if (!text(AI.chat(0), "user").contains(c[1])) {
                    R.fail("route_question", "the router did not get the visitor's question.", c[1], cut(text(AI.chat(0), "user")));
                    return;
                }
                if (!c[0].equals(r.path("desk").asString(""))) {
                    R.fail("route_question", "desk should be the router's choice.", c[0], cut(r.toString()));
                    return;
                }
                if (!text(AI.chat(1), "system").contains(c[2])) {
                    R.fail("route_question", "the second call should have the prompt of the chosen desk as its system prompt. DESKS holds one for each desk.", "the " + c[0] + " desk's prompt", cut(text(AI.chat(1), "system")));
                    return;
                }
                if (!text(AI.chat(1), "user").contains(c[1])) {
                    R.fail("route_question", "the chosen desk did not get the visitor's question.", c[1], cut(text(AI.chat(1), "user")));
                    return;
                }
                if (!"An answer from the desk.".equals(r.path("answer").asString(""))) {
                    R.fail("route_question", "answer should be the text of the second call.", "An answer from the desk.", cut(r.toString()));
                    return;
                }
            }
            R.pass("route_question", "Each question goes to the right desk first: the front desk for hours, the explainer for science, the planetarium desk for seats.");
        });
    }

    static final String FEEDBACK = "The word rainbow is too hard. Use an easier one.";

    /** The writer's n-th draft. It keeps every rule that Java can count, because the lesson recommends to test those first. */
    static String draft(int n) {
        return "Draft " + n + ": in the Prism room, white light turns into a rainbow. Which colour do you see at the top?";
    }

    static String asLabel(int n) {
        return "{\"text\":\"" + draft(n) + "\",\"drafts\":" + n + "}";
    }

    /** True when the right draft came back and only the number is wrong; then it says so. */
    static boolean onlyTheNumber(JsonNode label, int n) {
        if (!draft(n).equals(label.path("text").asString("").strip()) || label.path("drafts").asInt() == n) return false;
        R.fail("improve_loop", "the right label came back, but its number is wrong. Count every draft, the first one too.", "drafts: " + n, "drafts: " + label.path("drafts"));
        return true;
    }

    /** Asks for a label. The writer writes draft(1), draft(2) and so on; the reviewer approves from the given draft on. */
    JsonNode label(int approvedFrom) throws Exception {
        AI.reset();
        AtomicInteger drafts = new AtomicInteger();
        AtomicInteger reviews = new AtomicInteger();
        AI.script = b -> !isReview(b) ? FakeOpenAi.Reply.text(draft(drafts.incrementAndGet()))
                : FakeOpenAi.Reply.text(reviews.incrementAndGet() >= approvedFrom ? "{\"approved\": true, \"feedback\": \"Good.\"}"
                        : "{\"approved\": false, \"feedback\": \"" + FEEDBACK + "\"}");
        return JSON.readTree(call("/agent/label", "exhibit", "Prism room"));
    }

    @Test
    void improveLoop() {
        R.task("improve_loop", () -> {
            JsonNode second = label(2);
            int review = -1, rewrite = -1;
            for (int i = 0; i < AI.chatRequests.size(); i++) {
                if (isReview(AI.chatRequests.get(i))) {
                    if (review < 0) review = i;
                } else if (review >= 0 && rewrite < 0) rewrite = i;
            }
            if (review < 0) {
                R.fail("improve_loop", "the draft was never reviewed. Ask the REVIEWER for a Review of the draft.");
                return;
            }
            if (!all(review).contains("Draft 1")) {
                R.fail("improve_loop", "the reviewer did not get the draft, so it has nothing to review.");
                return;
            }
            if (rules() != null && !all(review).contains(rules())) {
                R.fail("improve_loop", "the reviewer did not get the RULES, so it cannot know what to look for.");
                return;
            }
            if (rewrite < 0) {
                R.fail("improve_loop", "the reviewer rejected the first draft, and nobody rewrote it.");
                return;
            }
            if (!all(rewrite).contains(FEEDBACK)) {
                R.fail("improve_loop", "the rewrite should include the reviewer's feedback, so the writer knows what to change.");
                return;
            }
            if (!all(rewrite).contains("Draft 1")) {
                R.fail("improve_loop", "the writer got the feedback, but not its last draft. Without it, it writes a new label instead of repairing this one.");
                return;
            }
            if (onlyTheNumber(second, 2)) return;
            if (!draft(2).equals(second.path("text").asString("").strip())) {
                R.fail("improve_loop", "after a rejected first draft, rewrite once and stop when the second is approved.", asLabel(2), cut(second.toString()));
                return;
            }
            JsonNode atOnce = label(1);
            if (!draft(1).equals(atOnce.path("text").asString("").strip()) || AI.chatRequests.size() != 2) {
                R.fail("improve_loop", "a first draft that is approved at once is finished: one draft, one review, no rewrite.", asLabel(1) + " after 2 calls", cut(atOnce.toString()) + " after " + AI.chatRequests.size() + " calls");
                return;
            }
            if (onlyTheNumber(atOnce, 1)) return;
            JsonNode never = label(50);
            if (AI.chatRequests.size() > 6) {
                R.fail("improve_loop", "when the reviewer never approves, stop after 3 drafts.", "3 drafts, at most 6 calls", never.path("drafts") + " drafts, " + AI.chatRequests.size() + " calls");
                return;
            }
            if (!draft(3).equals(never.path("text").asString("").strip())) {
                R.fail("improve_loop", "when the reviewer never approves, stop after 3 drafts and return the last one.", asLabel(3), cut(never.toString()));
                return;
            }
            if (onlyTheNumber(never, 3)) return;
            R.pass("improve_loop", "Write, review, rewrite: the writer gets the feedback and its last draft, and the loop always ends.");
        });
    }
}
