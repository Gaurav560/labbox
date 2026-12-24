package com.setu;

import dev.langchain4j.agentic.AgenticServices;
import dev.langchain4j.agentic.supervisor.SupervisorAgent;
import dev.langchain4j.agentic.supervisor.SupervisorResponseStrategy;
import dev.langchain4j.model.chat.ChatModel;

/** Pure agentic AI: a supervisor plans which agents to call, in which order, to answer a request. */
public final class Supervisor {

    /** House rules for the planner: what it cannot know from the agents' descriptions alone. */
    static final String CONTEXT = "The fare agent returns the fare for ONE adult. When several adults travel, multiply"
            + " that fare by the number of adults, and show the sum in the answer. Answer in English.";

    private Supervisor() {
    }

    // TODO (task tool_agent): make an agent of Specialists.FareAgent that can look up a fare: it needs the RailTools, and it
    //   stores its answer in the shared scope as "fare".
    public static Specialists.FareAgent fareAgent(ChatModel model) {
        return null;
    }

    public static Specialists.DateAgent dateAgent(ChatModel model) {
        return AgenticServices.agentBuilder(Specialists.DateAgent.class)
                .chatModel(model)
                .tools(new RailTools())
                .outputKey("date")
                .build();
    }

    // TODO (task supervisor_agent): make a supervisor that plans with the two agents above. It must know the house rules in
    //   CONTEXT, and answer the passenger with a summary of the whole request, not with the last agent's
    //   raw result.
    public static SupervisorAgent supervisor(ChatModel model) {
        return null;
    }
}
