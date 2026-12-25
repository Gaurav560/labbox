package com.setu.check;

import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Models;
import com.setu.Specialists;
import com.setu.Supervisor;

import dev.langchain4j.agentic.supervisor.SupervisorAgent;
import dev.langchain4j.model.chat.ChatModel;

class Ch29Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static ChatModel model() {
        return Models.chatModel(FAKE.baseUrl(), "k");
    }

    /** The fare agent's model asks for the fare tool once, then answers with the tool's result. */
    static FakeOpenAi.Reply fareAgentModel(String body) {
        return body.contains("\"role\":\"tool\"") || body.contains("\"role\" : \"tool\"")
                ? FakeOpenAi.Reply.text("420")
                : FakeOpenAi.Reply.tool("fare", "{\"destination\": \"Ratnagiri\"}");
    }

    @Test
    void toolAgent() {
        R.task("tool_agent", () -> {
            Specialists.FareAgent agent = Supervisor.fareAgent(model());
            if (agent == null) {
                R.fail("tool_agent", "Supervisor.fareAgent(model) returned null. Build an agent from the Specialists.FareAgent interface, the way dateAgent below it is built.");
                return;
            }
            FAKE.reset();
            FAKE.script = Ch29Check::fareAgentModel;
            int got;
            try {
                got = agent.fare("Ratnagiri");
            } catch (RuntimeException e) {
                R.fail("tool_agent", "The model asked for the fare tool, but the agent has no tools. Give RailTools to its builder.");
                return;
            }
            List<String> offered = FakeOpenAi.tools(FAKE.chat(0));
            if (!offered.contains("fare")) {
                R.fail("tool_agent", "The agent's model was not offered the fare tool. Give RailTools to the agent's builder.", "[fare, nextDate]", offered.toString());
                return;
            }
            String asked = String.join(" ", FakeOpenAi.texts(FAKE.chat(0), "user"));
            if (!asked.contains("Ratnagiri")) {
                R.fail("tool_agent", "The agent asked its model for a fare, but did not say to which station. Keep {{destination}} in the prompt of FareAgent.", "a question with Ratnagiri in it", asked);
                return;
            }
            if (got != 420) {
                R.fail("tool_agent", "The tool said 420 and the model repeated it, so fare(\"Ratnagiri\") should return 420.", "420", String.valueOf(got));
                return;
            }
            if (!(agent instanceof dev.langchain4j.agentic.planner.AgentInstance)) {
                R.fail("tool_agent", "fare(...) works, but this object is a plain AI Service. A supervisor can plan only with agents, which have a description and a name for their answer in the shared scope: build it with AgenticServices.agentBuilder, like dateAgent below it.");
                return;
            }
            if (agent instanceof dev.langchain4j.agentic.planner.AgentInstance a && !"fare".equals(a.outputKey())) {
                R.fail("tool_agent", "The agent finds the fare. In the shared scope its answer must also be called fare: give the builder that output key.", "fare", String.valueOf(a.outputKey()));
                return;
            }
            R.pass("tool_agent", "An agent with a tool: it asks RailTools for the fare instead of guessing it.");
        });
    }

    /** One agent in the planner's instructions: {'fare$0', 'Finds the fare ...', [destination: String]}. */
    static final Pattern AGENT = Pattern.compile("\\{'([^']+)', '.*?', \\[([^\\]]*)\\]\\}", Pattern.DOTALL);

    /** The agents that the first planner call was told about: their arguments and their names. Names and descriptions are the learner's own choice. */
    static Map<String, String> plannedWith() {
        Map<String, String> agents = new java.util.LinkedHashMap<>();
        if (FAKE.chatRequests.isEmpty()) return agents;
        var found = AGENT.matcher(String.join(" ", FakeOpenAi.texts(FAKE.chat(0), "system")));
        while (found.find()) {
            String argument = found.group(2).split(":")[0].strip();
            if (!argument.equals("argument1")) agents.put(argument, found.group(1));   // argument1: LangChain4j's own example of the format
        }
        return agents;
    }

    /** The house rules as they stand in the learner's file: the lesson asks for one more sentence in them. */
    static String houseRules() {
        try {
            var field = Supervisor.class.getDeclaredField("CONTEXT");
            field.setAccessible(true);
            String text = String.valueOf(field.get(null));
            return text.isBlank() ? "fare for ONE adult" : text;
        } catch (ReflectiveOperationException e) {
            return "fare for ONE adult";
        }
    }

    @Test
    void supervisorAgent() {
        R.task("supervisor_agent", () -> {
            SupervisorAgent supervisor;
            try {
                supervisor = Supervisor.supervisor(model());
            } catch (RuntimeException e) {
                if (Supervisor.fareAgent(model()) != null) throw e;
                R.fail("supervisor_agent", "The supervisor needs the agent from Supervisor.fareAgent(model), which still returns null: finish the task before this one (tool_agent) first.");
                return;
            }
            if (supervisor == null) {
                R.fail("supervisor_agent", "Supervisor.supervisor(model) returned null. Build a supervisor with the model and the two agents, then give it the house rules and the kind of answer you want.");
                return;
            }
            FAKE.reset();
            int[] plans = {0};
            boolean[] scored = {false};
            FAKE.script = b -> {
                if (b.contains("You are a planner expert")) {
                    plans[0]++;
                    return FakeOpenAi.Reply.text(plans[0] == 1
                            ? "{\"agentName\": \"" + plannedWith().getOrDefault("destination", "fare") + "\", \"arguments\": {\"destination\": \"Ratnagiri\"}}"
                            : "{\"agentName\": \"done\", \"arguments\": {\"response\": \"Two adults to Ratnagiri pay Rs 840 in total.\"}}");
                }
                if (b.contains("You are a response evaluator")) {   // the strategy SCORED: a model compares the last result with the recap
                    scored[0] = true;
                    return FakeOpenAi.Reply.text("{\"score1\": 0.9, \"score2\": 0.4}");
                }
                return fareAgentModel(b);
            };
            String got = null;
            Throwable broke = null;
            try {
                got = String.valueOf(supervisor.invoke("How much do 2 adults pay to Ratnagiri?"));
            } catch (RuntimeException e) {
                broke = e;
                while (broke.getCause() != null && broke.getCause() != broke) broke = broke.getCause();   // LangChain4j wraps the real error
            }
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("supervisor_agent", "The supervisor asked no model for a plan. The agents have their own model, and the planner needs one too: give it to the supervisor's builder.",
                        "a first call: the planner", broke == null ? "no call" : R.shortError(broke));
                return;
            }
            Map<String, String> agents = plannedWith();
            if (!agents.containsKey("destination") || !agents.containsKey("day")) {
                R.fail("supervisor_agent", "The planner should be told about both agents, your fare agent and the date agent. Give both to the supervisor as its sub-agents.",
                        "the fare agent and the date agent", agents.isEmpty() ? "no agent" : "only " + String.join(", ", agents.values()));
                return;
            }
            if (broke != null) {
                R.fail("supervisor_agent", "The planner chose the fare agent, and that agent stopped with an error. If the first task has not passed yet, finish the fare agent first.",
                        "Two adults to Ratnagiri pay Rs 840 in total.", R.shortError(broke));
                return;
            }
            String plan = String.join(" ", FakeOpenAi.texts(FAKE.chat(0), "system"));
            if (!plan.contains(houseRules())) {
                R.fail("supervisor_agent", "The planner does not know that fares are for one adult, so it may give 2 adults the price of one. Give the house rules in CONTEXT to the supervisor as its context.");
                return;
            }
            if (!houseRules().matches("(?is).*(adult|person|people|passenger|travell?er|multipl).*")) {
                R.fail("supervisor_agent", "The house rules in CONTEXT no longer say that a fare is for one adult, so the planner may give 2 adults the price of one. Put that sentence back; you may add more.");
                return;
            }
            if (plans[0] != 2 || FAKE.chatRequests.size() < 4) {
                R.fail("supervisor_agent", "The planner chose the fare agent, and then the run ended without the planner's answer. Both agents must be sub-agents of the supervisor. (If you gave it a limit for the agents' calls: two agents are needed for the family's request, one after the other.)",
                        "plan, fare agent (2 calls), plan", FAKE.chatRequests.size() + " model calls");
                return;
            }
            if (!"Two adults to Ratnagiri pay Rs 840 in total.".equals(got)) {
                R.fail("supervisor_agent", scored[0]
                        ? "With the strategy SCORED a model picks the better of two answers, the last agent's result or the planner's recap. Here it picked the result, and the family got a bare number. Choose the strategy that returns the recap every time."
                        : "With the default strategy the answer is the last agent's raw result. Choose the response strategy that returns the planner's summary.",
                        "Two adults to Ratnagiri pay Rs 840 in total.", String.valueOf(got));
                return;
            }
            R.pass("supervisor_agent", "The model planned the steps itself: call the fare agent, then answer with a summary. Pure agentic AI.");
        });
    }
}
