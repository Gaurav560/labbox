package com.setu.check;

import java.util.List;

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
            if (got != 420) {
                R.fail("tool_agent", "The tool said 420 and the model repeated it, so fare(\"Ratnagiri\") should return 420.", "420", String.valueOf(got));
                return;
            }
            if (agent instanceof dev.langchain4j.agentic.planner.AgentInstance a && !"fare".equals(a.outputKey())) {
                R.fail("tool_agent", "The agent finds the fare. In the shared scope its answer must also be called fare: give the builder that output key.", "fare", String.valueOf(a.outputKey()));
                return;
            }
            R.pass("tool_agent", "An agent with a tool: it asks RailTools for the fare instead of guessing it.");
        });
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
            FAKE.script = b -> {
                if (b.contains("You are a planner expert")) {
                    plans[0]++;
                    return FakeOpenAi.Reply.text(plans[0] == 1
                            ? "{\"agentName\": \"fare\", \"arguments\": {\"destination\": \"Ratnagiri\"}}"
                            : "{\"agentName\": \"done\", \"arguments\": {\"response\": \"Two adults to Ratnagiri pay Rs 840 in total.\"}}");
                }
                return fareAgentModel(b);
            };
            String got;
            try {
                got = String.valueOf(supervisor.invoke("How much do 2 adults pay to Ratnagiri?"));
            } catch (RuntimeException e) {
                R.fail("supervisor_agent", "The supervisor chose an agent, and that agent stopped with an error. If the first task has not passed yet, finish the fare agent first.",
                        "Two adults to Ratnagiri pay Rs 840 in total.", R.shortError(e));
                return;
            }
            String plan = FAKE.chatRequests.get(0);
            if (!plan.contains("Finds the fare in rupees") || !plan.contains("Finds the date of the next")) {
                R.fail("supervisor_agent", "The supervisor's planner should be told about both agents, the fare agent and the date agent.");
                return;
            }
            if (!plan.contains("fare for ONE adult")) {
                R.fail("supervisor_agent", "The planner does not know that fares are for one adult, so it may give 2 adults the price of one. Give the house rules in CONTEXT to the supervisor as its context.");
                return;
            }
            if (plans[0] != 2 || FAKE.chatRequests.size() < 4) {
                R.fail("supervisor_agent", "The planner chose the fare agent, but it did not run. Both agents must be sub-agents of the supervisor.",
                        "plan, fare agent (2 calls), plan", FAKE.chatRequests.size() + " model calls");
                return;
            }
            if (!"Two adults to Ratnagiri pay Rs 840 in total.".equals(got)) {
                R.fail("supervisor_agent", "With the default strategy the answer is the last agent's raw result. Choose the response strategy that returns the planner's summary.",
                        "Two adults to Ratnagiri pay Rs 840 in total.", String.valueOf(got));
                return;
            }
            R.pass("supervisor_agent", "The model planned the steps itself: call the fare agent, then answer with a summary. Pure agentic AI.");
        });
    }
}
