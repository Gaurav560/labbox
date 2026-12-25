package com.setu.check;

import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.DeskWorkflow;
import com.setu.Experts;
import com.setu.Flows;
import com.setu.Models;
import com.setu.Review;
import com.setu.TopicClassifier;

import dev.langchain4j.agentic.AgenticServices;
import dev.langchain4j.agentic.UntypedAgent;
import dev.langchain4j.model.chat.ChatModel;

class Ch28Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static ChatModel model() {
        return Models.chatModel(FAKE.baseUrl(), "k");
    }

    /** What really went wrong: LangChain4j wraps an error of the learner's code in an AgentInvocationException. */
    static Throwable cause(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        return t;
    }

    /** The kind of an error and its message, without Java's remark in brackets about modules and class loaders. */
    static String told(Throwable t) {
        return R.shortError(t).replaceAll(" \\([^()]* module .*", "");
    }

    /** A condition that treats the topic as a text, as in the lesson's example with the language. */
    static boolean readAsText(Throwable t) {
        return t instanceof ClassCastException && String.valueOf(t.getMessage()).startsWith("class com.setu.Topic cannot be cast");
    }

    static final String ENUM = "The topic in the scope is a Topic, an enum, and one of your conditions reads it as a text. Compare it with Topic.REFUND or Topic.TIMETABLE, and give Topic.OTHER as the default value.";

    /** Classify as the given topic; each desk answers with its own name, so the check sees which desk ran. */
    static String route(String topic) {
        desksAnswer(topic);
        UntypedAgent desks = Flows.desks(model());
        DeskWorkflow flow = AgenticServices.sequenceBuilder(DeskWorkflow.class)
                .subAgents(AgenticServices.agentBuilder(TopicClassifier.class).chatModel(model()).outputKey("topic").build(), desks)
                .outputKey("reply").build();
        return flow.handle("a message");
    }

    static void desksAnswer(String topic) {
        FAKE.reset();
        FAKE.script = b -> {
            if (from(TopicClassifier.class, b)) return FakeOpenAi.Reply.text(topic);
            if (from(Experts.RefundDesk.class, b)) return FakeOpenAi.Reply.text("refund desk");
            if (from(Experts.TimetableDesk.class, b)) return FakeOpenAi.Reply.text("timetable desk");
            if (from(Experts.GeneralDesk.class, b)) return FakeOpenAi.Reply.text("general desk");
            return FakeOpenAi.Reply.text("?");
        };
    }

    /** True when a request came from this agent: it holds the longest fixed part of the agent's own prompt, whatever the learner wrote there. */
    static boolean from(Class<?> agent, String request) {
        String prompt = String.join("\n", agent.getMethods()[0].getAnnotation(dev.langchain4j.service.UserMessage.class).value());
        String longest = java.util.Arrays.stream(prompt.split("\\{\\{[^}]*\\}\\}")).max(java.util.Comparator.comparingInt(String::length)).orElse(prompt).strip();
        var json = tools.jackson.databind.json.JsonMapper.builder().build().readTree(request);
        return !longest.isEmpty() && String.join(" ", FakeOpenAi.texts(json, "user")).contains(longest);
    }

    @Test
    void conditionalRoute() {
        R.task("conditional_route", () -> {
            if (Flows.desks(model()) == null) {
                R.fail("conditional_route", "Flows.desks(model) returned null. Build a conditional workflow, with one pair of a condition and an agent for each desk.");
                return;
            }
            String[][] cases = {{"REFUND", "refund desk"}, {"TIMETABLE", "timetable desk"}, {"FARES", "general desk"}, {"COMPLAINT", "general desk"}, {"OTHER", "general desk"}};
            for (String[] c : cases) {
                String got;
                try {
                    got = route(c[0]);
                } catch (RuntimeException e) {
                    Throwable why = cause(e);
                    R.fail("conditional_route", readAsText(why) ? ENUM : "With a " + c[0] + " message your workflow stopped with an error.", c[1], told(why));
                    return;
                }
                int deskCalls = FAKE.chatRequests.size() - 1;
                if (deskCalls != 1) {
                    R.fail("conditional_route", "For a " + c[0] + " message exactly one desk should answer, but " + deskCalls + " did. " + (deskCalls == 0 ? (c[0].equals("REFUND") || c[0].equals("TIMETABLE")
                            ? "The condition of its own desk was not true. The topic is a Topic, an enum: it is never equal to the text \"" + c[0] + "\". Compare it with Topic." + c[0] + "."
                            : "No condition was true for this topic, so nobody would answer the passenger. The third desk takes every topic that the other two do not.")
                            : "Two conditions were true at the same time. Make sure that only one can be."),
                            "1 desk", deskCalls + " desks");
                    return;
                }
                if (!c[1].equals(got)) {
                    R.fail("conditional_route", got == null || got.equals("null")
                            ? "For a " + c[0] + " message one desk answered, but its answer is not in the scope as \"reply\". Give every desk that output key."
                            : c[0].equals("REFUND") && "general desk".equals(got)
                            ? "A REFUND message went to the general desk, so the condition of the refund desk does not see the topic. It stands in the scope under the name \"topic\", and it is a Topic, an enum: compare it with Topic.REFUND."
                            : "A " + c[0] + " message went to the wrong desk. Look at the condition in front of each desk. (The topic is a Topic, an enum: it is never equal to the text \"" + c[0] + "\".)", c[1], String.valueOf(got));
                    return;
                }
            }
            // Nobody wrote a topic: the general desk answers this too.
            desksAnswer("OTHER");
            String broke = "";
            try {
                Flows.desks(model()).invoke(Map.of("message", "a message"));
            } catch (RuntimeException e) {
                broke = told(cause(e));
            }
            if (!broke.isEmpty() || FAKE.chatRequests.size() != 1 || !from(Experts.GeneralDesk.class, FAKE.lastChat())) {
                R.fail("conditional_route", "Every topic reaches the right desk. But when there is no topic in the scope at all, the general desk should answer. Read the topic with a default: scope.readState(name, default).",
                        "general desk", broke.isEmpty() ? FAKE.chatRequests.size() + " desks" : broke);
                return;
            }
            R.pass("conditional_route", "Code chose the desk, not the model: REFUND, TIMETABLE and everything else each went to their own agent.");
        });
    }

    /** More calls than three rounds can need. */
    static final int TOO_MANY = 12;

    /** One run of the review loop. Writes down who was called; a loop that never ends is stopped, because the fake model then refuses. */
    static String review(UntypedAgent loop, String reply, List<String> calls, java.util.function.UnaryOperator<String> model) {
        calls.clear();
        FAKE.reset();
        FAKE.script = b -> {
            if (calls.size() >= TOO_MANY) return FakeOpenAi.Reply.error(400, "the check stopped an endless loop");
            String agent = from(Review.ReplyScorer.class, b) ? "score" : "edit";
            calls.add(agent);
            return FakeOpenAi.Reply.text(model.apply(agent));
        };
        try {
            return String.valueOf(loop.invokeWithAgenticScope(Map.of("reply", reply)).agenticScope().readState("reply"));
        } catch (RuntimeException e) {
            if (calls.size() < TOO_MANY) throw e;
            return null;
        }
    }

    @Test
    void reviewLoop() {
        R.task("review_loop", () -> {
            UntypedAgent loop = Flows.reviewLoop(model());
            if (loop == null) {
                R.fail("review_loop", "Flows.reviewLoop(model) returned null. Build a loop with the scorer and the editor, a maximum of three rounds, and a condition for leaving it.");
                return;
            }
            List<String> calls = new CopyOnWriteArrayList<>();
            String reply;
            try {
                reply = review(loop, "Hello!!! So sorry!!! We will refund you everything immediately, I promise, today, now.", calls,
                        agent -> agent.equals("edit") ? "We are sorry. Your refund will reach you in 5 working days." : calls.size() == 1 ? "0.3" : "0.9");
            } catch (RuntimeException e) {
                Throwable why = cause(e);
                R.fail("review_loop", "Your loop stopped with an error after " + calls + "." + (why instanceof ClassCastException
                        ? " The score in the scope is a double. Read it with a double as the default value, 0.0 and not 0." : ""), "[score, edit, score]", told(why));
                return;
            }
            if (!List.of("score", "edit", "score").equals(calls)) {
                R.fail("review_loop", "Score 0.3, then an edit, then 0.9 should stop the loop. " + (List.of("score", "edit", "score", "edit").equals(calls)
                        ? "Here the editor ran once more after the 0.9. The condition must be tested after each agent, not only at the end of a round."
                        : List.of("score").equals(calls) ? "Here the loop ended after the first score, 0.3. It may end only at 0.8 or more: look at the comparison, and at the default value that you read the score with (0.0, not a high one)."
                        : calls.size() >= 6 && calls.contains("edit") ? "Here the loop went on after the 0.9. Its condition reads the \"score\" from the scope, so the scorer must store its number under that name."
                        : !calls.contains("edit") ? "Here the editor never ran. The loop needs two agents: the scorer, then the editor."
                        : "The scorer goes first and the editor second, and the loop ends when the \"score\" in the scope is 0.8 or more."),
                        "[score, edit, score]", calls.toString());
                return;
            }
            if (!reply.startsWith("We are sorry.")) {
                R.fail("review_loop", "The editor's new reply should replace \"reply\" in the scope: build it with outputKey \"reply\".", "We are sorry. Your refund...", reply);
                return;
            }
            // Exactly 0.8 is good enough: the editor must not run.
            review(loop, "Good reply", calls, agent -> agent.equals("score") ? "0.8" : "Changed for nothing.");
            if (!List.of("score").equals(calls)) {
                R.fail("review_loop", "A reply that scores exactly 0.8 is good enough, so the loop should end after one call. Leave the loop at 0.8 or more, not only above 0.8.", "[score]", calls.toString());
                return;
            }
            review(loop, "Bad reply", calls, agent -> agent.equals("score") ? "0.2" : "Still not good.");
            if (calls.size() >= TOO_MANY) {
                R.fail("review_loop", "With a reply that never scores 0.8 your loop went on and on: the check stopped it after " + TOO_MANY + " model calls. Give the loop a maximum of three rounds (the maximum counts rounds, not calls). In real life every round costs money.",
                        "6 calls, then it stops", TOO_MANY + " calls and still going");
                return;
            }
            if (calls.size() != 6) {
                R.fail("review_loop", "A reply that never scores 0.8 should stop after three rounds, which is 6 model calls. Look at the maximum of the loop.", "6 calls", calls.size() + " calls");
                return;
            }
            R.pass("review_loop", "Score, edit, score: out as soon as it is good, and never more than three rounds, so the bill has a ceiling.");
        });
    }
}
