package com.setu;

import dev.langchain4j.agentic.AgenticServices;
import dev.langchain4j.model.chat.ChatModel;

/** Setu's agents, and the workflow that joins them. */
public final class Agents {

    private Agents() {
    }

    // TODO (task first_agent): make an agent of TopicClassifier, as the writer below is made of ReplyWriter. Its answer
    //   belongs in the shared scope under the name "topic": the writer looks for it there.
    public static TopicClassifier classifier(ChatModel model) {
        return null;
    }

    public static ReplyWriter writer(ChatModel model) {
        return AgenticServices.agentBuilder(ReplyWriter.class)
                .chatModel(model)
                .outputKey("reply")
                .build();
    }

    // TODO (task sequence_workflow): make one DeskWorkflow that runs the two agents above, one after the other: first the
    //   classifier, then the writer. What the workflow gives back is the writer's "reply".
    public static DeskWorkflow desk(ChatModel model) {
        return null;
    }
}
