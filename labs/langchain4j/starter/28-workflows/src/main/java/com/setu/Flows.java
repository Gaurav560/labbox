package com.setu;

import dev.langchain4j.agentic.AgenticServices;
import dev.langchain4j.agentic.UntypedAgent;
import dev.langchain4j.model.chat.ChatModel;

/** Workflows: agents joined by code you can read, test and predict. */
public final class Flows {

    private Flows() {
    }

    static <T> T agent(Class<T> type, ChatModel model, String outputKey) {
        return AgenticServices.agentBuilder(type).chatModel(model).outputKey(outputKey).build();
    }

    // TODO (task conditional_route): return a workflow that sends each message to exactly one desk, by the "topic" in the scope:
    //     REFUND to Experts.RefundDesk,
    //     TIMETABLE to Experts.TimetableDesk,
    //     every other topic to Experts.GeneralDesk.
    //   The helper method agent above builds a desk. Every desk stores its answer as "reply".
    //   A topic may be missing in the scope: read it with Topic.OTHER as the default.
    public static UntypedAgent desks(ChatModel model) {
        return null;
    }

    // TODO (task review_loop): return a loop of two agents: Review.ReplyScorer stores its number as "score", then
    //   Review.ReplyEditor stores a better text as "reply". Stop as soon as the score is 0.8 or more, and after
    //   three rounds in any case.
    public static UntypedAgent reviewLoop(ChatModel model) {
        return null;
    }

    /** The whole desk: classify, route to a specialist, then review. */
    public static DeskWorkflow desk(ChatModel model) {
        return AgenticServices.sequenceBuilder(DeskWorkflow.class)
                .subAgents(agent(TopicClassifier.class, model, "topic"), desks(model), reviewLoop(model))
                .outputKey("reply")
                .build();
    }
}
