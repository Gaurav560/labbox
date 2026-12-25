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

    /** One of the learner's own constants (they may have changed its text), or the given text when it is gone. */
    static String constant(String name, String otherwise) {
        try {
            var field = AgentController.class.getDeclaredField(name);
            field.setAccessible(true);
            return (String) field.get(null);
        } catch (ReflectiveOperationException | RuntimeException e) {
            return otherwise;
        }
    }

    static boolean holds(String text, String part) {
        return text.replaceAll("\\s+", " ").contains(part.replaceAll("\\s+", " ").strip());
    }

    /** Everything the model read in the i-th call. */
    static String all(int i) {
        JsonNode request = AI.chat(i);
        return text(request, "system") + "\n" + text(request, "user") + "\n" + text(request, "assistant");
    }

    /** The field desk of a Routing in a JSON schema: in the prompt (there its quotes are escaped) or in a field of its own. */
    static final java.util.regex.Pattern SHAPE_OF_ROUTING = java.util.regex.Pattern.compile("\"desk\\\\?\"");
    static final java.util.regex.Pattern SHAPE_OF_REVIEW = java.util.regex.Pattern.compile("\"approved\\\\?\"");

    @Test
    void routeQuestion() {
        R.task("route_question", () -> {
            String[][] cases = {{"VISIT", "Are you open on Sunday?", "front desk"}, {"EXHIBITS", "Why does the pendulum turn?", "science explainer"},
                    {"BOOKING", "Can I get two seats for the 4 o clock show?", "planetarium desk"}};
            for (String[] c : cases) {
                AI.reset();
                // A request with the schema of a Routing gets JSON, the router's prompt without a schema gets one word.
                AI.script = b -> FakeOpenAi.Reply.text(SHAPE_OF_ROUTING.matcher(b).find() ? "{\"desk\": \"" + c[0] + "\"}"
                        : b.contains("You sort visitor questions") ? c[0] : "An answer from the desk.");
                Exception problem = null;
                String body = "";
                try {
                    body = call("/agent/route", "q", c[1]);
                } catch (Exception e) {
                    problem = e;
                }
                if (AI.chatRequests.isEmpty() && problem != null) throw problem;
                if (!AI.chatRequests.isEmpty() && !holds(text(AI.chat(0), "system"), constant("ROUTER", "You sort visitor questions"))
                        && (problem != null || AI.chatRequests.size() > 1)) {
                    R.fail("route_question", "the first call chooses the desk, and it needs ROUTER as its system prompt: that text says what belongs to each desk.", "ROUTER as the system prompt", cut(text(AI.chat(0), "system")).isBlank() ? "no system prompt" : cut(text(AI.chat(0), "system")));
                    return;
                }
                if (!AI.chatRequests.isEmpty() && holds(text(AI.chat(0), "system"), constant("ROUTER", "You sort visitor questions")) && !SHAPE_OF_ROUTING.matcher(AI.chatRequests.get(0)).find()) {
                    R.fail("route_question", "the router was not told the shape of its answer. Let the first call end with entity(...) and the record Routing: then the model can only choose one of your desks.");
                    return;
                }
                if (problem != null && AI.chatRequests.size() < 2) {
                    R.fail("route_question", "routing takes two calls: the first only chooses the desk (ROUTER, as a Routing), the second answers as that desk.", "2 calls", "1 call, and then an error");
                    return;
                }
                if (problem != null) throw problem;
                if (AI.chatRequests.size() != 2) {
                    R.fail("route_question", "routing takes two calls: the first only chooses the desk (ROUTER), the second answers as that desk.", "2 calls", AI.chatRequests.size() + (AI.chatRequests.size() == 1 ? " call" : " calls"));
                    return;
                }
                JsonNode r = JSON.readTree(body);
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
                for (String[] other : cases) {
                    if (other == c || !text(AI.chat(1), "system").contains(other[2])) continue;
                    R.fail("route_question", "the second call got the prompt of another desk as well. Only the chosen desk's own prompt belongs there: a short prompt with one job is followed better, and costs less.", "only the " + c[0] + " desk's prompt", "the " + other[0] + " desk's prompt, too");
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

    /** What the reviewer says to the first draft, and to every later one. */
    static final String[] FEEDBACK = {"The word rainbow is too hard. Use an easier one.", "The word colour is too hard, too. Use another one."};

    /** Is this request a review? It asks for the shape of a Review, or it has the reviewer's prompt and brings no feedback. */
    static boolean isReview(String body) {
        return SHAPE_OF_REVIEW.matcher(body).find() || body.contains("You review exhibit labels") && !body.contains("too hard");
    }

    /** The calls that wrote (review false) or reviewed (true), by their numbers. */
    static List<Integer> calls(boolean review) {
        List<Integer> out = new ArrayList<>();
        for (int i = 0; i < AI.chatRequests.size(); i++) if (isReview(AI.chatRequests.get(i)) == review) out.add(i);
        return out;
    }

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
        AI.script = b -> {
            if (!isReview(b)) return FakeOpenAi.Reply.text(draft(drafts.incrementAndGet()));
            int n = reviews.incrementAndGet();
            return FakeOpenAi.Reply.text(n >= approvedFrom ? "{\"approved\": true, \"feedback\": \"Good.\"}"
                    : "{\"approved\": false, \"feedback\": \"" + FEEDBACK[Math.min(n, 2) - 1] + "\"}");
        };
        return JSON.readTree(call("/agent/label", "exhibit", "Prism room"));
    }

    /** Says what is missing in the n-th review, if anything is. */
    static boolean badReview(int call, int n) {
        String read = all(call);
        if (!holds(text(AI.chat(call), "system"), constant("REVIEWER", "You review exhibit labels"))) R.fail("improve_loop", "the review has no REVIEWER as its system prompt, so the model does not know that it is the reviewer.");
        else if (!read.contains("Draft " + n)) R.fail("improve_loop", n == 1 ? "the reviewer did not get the draft, so it has nothing to review." : "the reviewer got the first draft again, and never saw the new one. Review the draft that was written last.", "draft " + n + " in the review", n == 1 ? "no draft" : "draft 1");
        else if (!holds(read, constant("RULES", "at most 40 words"))) R.fail("improve_loop", "the reviewer did not get the RULES, so it cannot know what to look for.");
        else if (!SHAPE_OF_REVIEW.matcher(AI.chatRequests.get(call)).find()) R.fail("improve_loop", "the reviewer was not told the shape of its answer. End its call with entity(...) and the record Review: then approved is a true or a false, and no word that you have to search for.");
        else return false;
        return true;
    }

    /** Says what is missing in the request for a new draft after the n-th review, if anything is. */
    static boolean badRewrite(int call, int n) {
        String read = all(call);
        if (!read.contains("Draft " + n)) R.fail("improve_loop", n == 1 ? "the writer got the feedback, but not its last draft. Without it, it writes a new label instead of repairing this one." : "for the third draft the writer got its first one back, not its last one. The repairs of the round before are lost then.", "draft " + n + " in the request", read.contains("Draft 1") ? "draft 1" : "no draft");
        else if (!read.contains(FEEDBACK[n - 1])) R.fail("improve_loop", "the rewrite should include the reviewer's feedback on the last draft, so the writer knows what to change.", FEEDBACK[n - 1], n == 2 && read.contains(FEEDBACK[0]) ? FEEDBACK[0] : "no feedback");
        else if (!holds(read, constant("RULES", "at most 40 words"))) R.fail("improve_loop", "the writer got the draft and the feedback, but not the RULES. While it repairs one rule, it can break another that it does not know.");
        else if (!holds(text(AI.chat(call), "system"), constant("WRITER", "You write exhibit labels"))) R.fail("improve_loop", "the rewrite does not have WRITER as its system prompt. Every call starts from nothing, so the model has to be told each time who it is.", "WRITER as the system prompt", cut(text(AI.chat(call), "system")).isBlank() ? "no system prompt" : cut(text(AI.chat(call), "system")));
        else return false;
        return true;
    }

    @Test
    void improveLoop() {
        R.task("improve_loop", () -> {
            JsonNode second = label(2);
            List<Integer> writes = calls(false), reviews = calls(true);
            if (reviews.isEmpty()) {
                R.fail("improve_loop", "the draft was never reviewed. Ask the REVIEWER for a Review of the draft.");
                return;
            }
            if (badReview(reviews.get(0), 1)) return;
            for (int i = 1; i < reviews.size(); i++) {
                if (reviews.get(i) != reviews.get(i - 1) + 1) continue;
                R.fail("improve_loop", "the same draft was reviewed twice in a row. That is one paid call too many, and the second verdict can be another one than the first. Keep the Review in a variable: it has both, approved and feedback.", "one review for each draft", "two");
                return;
            }
            if (writes.size() < 2) {
                R.fail("improve_loop", "the reviewer rejected the first draft, and nobody rewrote it.");
                return;
            }
            if (badRewrite(writes.get(1), 1)) return;
            if (reviews.size() > 1 && badReview(reviews.get(1), 2)) return;
            if (draft(3).equals(second.path("text").asString("").strip())) {
                R.fail("improve_loop", "the second draft was good, and it was rewritten once more. Every new draft goes to the reviewer, and an approved one is finished.", asLabel(2), cut(second.toString()));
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
                R.fail("improve_loop", "the reviewer never approved. In this case there should be 3 drafts, and the last one comes back.", asLabel(3), cut(never.toString()));
                return;
            }
            List<Integer> all = calls(false);
            if (all.size() == 3 && badRewrite(all.get(2), 2)) return;
            if (onlyTheNumber(never, 3)) return;
            R.pass("improve_loop", "Write, review, rewrite: the writer gets the feedback and its last draft, and the loop always ends.");
        });
    }
}
