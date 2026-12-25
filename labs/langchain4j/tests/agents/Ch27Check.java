package com.setu.check;

import java.util.List;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.stream.Stream;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Agents;
import com.setu.DeskWorkflow;
import com.setu.Models;
import com.setu.Topic;
import com.setu.TopicClassifier;

import dev.langchain4j.agentic.AgenticServices;
import dev.langchain4j.agentic.planner.AgentInstance;
import dev.langchain4j.model.chat.Capability;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.request.ChatRequest;
import dev.langchain4j.model.chat.request.ChatRequestParameters;
import dev.langchain4j.model.chat.response.ChatResponse;

class Ch27Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();
    static final String REPLY = "Sorry about the delay. Our complaints team will reply within a day.";

    @AfterAll
    static void stop() { FAKE.stop(); }

    /** The agent whose method is running now: classify or write. */
    static volatile String asking = "?";

    /**
     * The model that the check hands out. It sees on the call stack which agent asks (the method classify or write), so the
     * learner may word both prompts freely, and whether LangChain4j's workflow code runs the agents or the learner's own.
     */
    static final class Spy implements ChatModel {
        final ChatModel real = Models.chatModel(FAKE.baseUrl(), "k");
        final List<String> askers = new CopyOnWriteArrayList<>();
        volatile boolean inWorkflow;

        @Override
        public ChatResponse doChat(ChatRequest request) {
            List<StackWalker.StackFrame> frames = StackWalker.getInstance().walk(Stream::toList);
            asking = frames.stream().filter(f -> f.getClassName().contains("$Proxy")).map(StackWalker.StackFrame::getMethodName)
                    .filter(Set.of("classify", "write")::contains).findFirst().orElse("?");
            askers.add(asking);
            if (frames.stream().anyMatch(f -> f.getClassName().startsWith("dev.langchain4j.agentic.internal."))) inWorkflow = true;
            return real.chat(request);
        }

        @Override
        public ChatRequestParameters defaultRequestParameters() { return real.defaultRequestParameters(); }

        @Override
        public Set<Capability> supportedCapabilities() { return real.supportedCapabilities(); }
    }

    /** The model answers the classifier with COMPLAINT, and the writer with a reply. */
    static void script() {
        FAKE.reset();
        FAKE.script = b -> FakeOpenAi.Reply.text(asking.equals("classify") ? "COMPLAINT" : REPLY);
    }

    /** Two agents may not store answers of different kinds under one name: LangChain4j says so when it builds the workflow. */
    static boolean sameKey(Throwable e) {
        return String.valueOf(R.cause(e).getMessage()).startsWith("Conflicting types for key");
    }

    @Test
    void firstAgent() {
        R.task("first_agent", () -> {
            script();
            Spy spy = new Spy();
            TopicClassifier classifier = Agents.classifier(spy);
            if (classifier == null) {
                R.fail("first_agent", "Agents.classifier(model) returned null. Build an agent from the TopicClassifier interface, the way the writer below it is built.");
                return;
            }
            Topic got;
            try {
                got = classifier.classify("The train was late again!");
            } catch (RuntimeException e) {
                if (!R.unreachable(e)) throw e;
                R.fail("first_agent", "The question did not reach the model that classifier(model) was given. Hand its parameter model to the builder, not another model.",
                        "a question to the given model", R.shortError(R.cause(e)));
                return;
            }
            if (spy.askers.isEmpty()) {
                R.fail("first_agent", "classify(...) answers, but nobody asked the model: the answer comes from your own code. Build an agent from the TopicClassifier interface, the way the writer below it is built.",
                        "one question to the model", "none");
                return;
            }
            if (got != Topic.COMPLAINT) {
                R.fail("first_agent", "The model answered COMPLAINT, so classify(...) should return Topic.COMPLAINT.", "COMPLAINT", String.valueOf(got));
                return;
            }
            if (!String.join(" ", FakeOpenAi.texts(FAKE.chat(-1), "user")).contains("The train was late again!")) {
                R.fail("first_agent", "The classifier asked the model, but without the passenger's message, so the model can only guess the topic. Keep {{message}} in the prompt of TopicClassifier.",
                        "a question with \"The train was late again!\" in it", String.join(" ", FakeOpenAi.texts(FAKE.chat(-1), "user")).lines().findFirst().orElse(""));
                return;
            }
            // Join it with the (given) writer: the writer reads {{topic}}, so this works only if the classifier stores "topic".
            script();
            Spy both = new Spy();
            Throwable broke = null;
            try {
                DeskWorkflow pair = AgenticServices.sequenceBuilder(DeskWorkflow.class)
                        .subAgents(Agents.classifier(both), Agents.writer(both)).outputKey("reply").build();
                pair.handle("The train was late again!");
            } catch (RuntimeException e) {
                broke = e;
            }
            if (broke != null || !both.askers.equals(List.of("classify", "write"))) {
                String key = classifier instanceof AgentInstance a && a.outputKey() != null ? a.outputKey() : "";
                String why = !(classifier instanceof AgentInstance)
                        ? "but this object is a plain AI Service. A workflow needs an agent, which has a name for its answer in the shared scope: build it with AgenticServices.agentBuilder, like the writer below it."
                        : key.isEmpty() ? "but its answer has no name in the shared scope, so the next agent cannot find it. Tell the builder: the output key is \"topic\"."
                        : !key.equals("topic") ? "but its answer lands in the shared scope under the name \"" + key + "\". The writer looks for \"topic\"."
                        : "but not in a workflow with the writer: " + (broke == null ? "the model was asked by " + both.askers : R.stopped(broke)) + ".";
                R.fail("first_agent", "The classifier works alone, " + why);
                return;
            }
            R.pass("first_agent", "An agent: an AI Service with a description, whose answer lands in the shared scope as \"topic\".");
        });
    }

    @Test
    void sequenceWorkflow() {
        R.task("sequence_workflow", () -> {
            DeskWorkflow desk;
            Spy spy = new Spy();
            try {
                desk = Agents.desk(spy);
            } catch (RuntimeException e) {
                if (Agents.classifier(new Spy()) == null) {
                    R.fail("sequence_workflow", "The desk needs the agent from Agents.classifier(model), which still returns null: finish the task before this one (first_agent) first.");
                } else if (sameKey(e)) {
                    R.fail("sequence_workflow", "Two answers of different kinds would have one name in the scope (" + R.firstLine(R.cause(e))
                            + "). The classifier stores a Topic as \"topic\", the writer a text as \"reply\", and the desk gives back the writer's text.");
                } else {
                    throw e;
                }
                return;
            }
            if (desk == null) {
                R.fail("sequence_workflow", "Agents.desk(model) returned null. Build a sequence from the DeskWorkflow interface, and give it the two agents.");
                return;
            }
            script();
            String got;
            try {
                got = desk.handle("The 7:15 was 40 minutes late!");
            } catch (RuntimeException e) {
                String why = R.firstLine(R.cause(e));
                R.fail("sequence_workflow", "The workflow stopped: " + why + "." + (why.contains("topic")
                        ? " The writer needs the \"topic\" that the classifier stores. So the classifier must be in the sequence, it must run first, and its output key must be \"topic\"."
                        : why.contains("does not have a user message") ? " DeskWorkflow has no prompt of its own: it is not one agent, it joins the two. Build it with AgenticServices.sequenceBuilder." : ""));
                return;
            }
            if (!spy.askers.equals(List.of("classify", "write"))) {
                String ran = spy.askers.isEmpty() ? "none of them" : String.join(", then ", spy.askers);
                R.fail("sequence_workflow", spy.askers.equals(List.of("classify")) ? "Only the classifier ran, so nobody wrote a reply. The writer is the second agent of the sequence."
                        : spy.askers.isEmpty() ? "handle(...) came back, but no agent asked the model. Give the sequence its two sub-agents, built with the model that desk was given."
                        : "One call of handle(...) made " + spy.askers.size() + " calls to the model. It must make exactly two: the classifier, then the writer, each once.",
                        "classify, then write", ran);
                return;
            }
            if (!REPLY.equals(got)) {
                R.fail("sequence_workflow", got == null
                        ? "Both agents ran, but handle(...) returned null. Tell the sequence which value of the scope is its answer: its output key is \"reply\"."
                        : "handle(...) should return the text of the writer as it is.", REPLY, String.valueOf(got));
                return;
            }
            if (!spy.inWorkflow) {
                R.fail("sequence_workflow", "Right result, but in plain Java: your own code called the two agents, and no shared scope took part. Now let LangChain4j join them, with AgenticServices.sequenceBuilder, like the lost-property office in the lesson.");
                return;
            }
            R.pass("sequence_workflow", "Two agents, one workflow: the classifier wrote \"topic\", the writer read it, and you called one method.");
        });
    }
}
