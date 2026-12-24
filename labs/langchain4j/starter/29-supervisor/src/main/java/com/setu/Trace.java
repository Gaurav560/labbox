package com.setu;

import dev.langchain4j.data.message.ToolExecutionResultMessage;
import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.listener.ChatModelListener;
import dev.langchain4j.model.chat.listener.ChatModelResponseContext;

/** Prints every model call: its tokens, what the model read last, and what it answered. */
public class Trace implements ChatModelListener {

    @Override
    public void onResponse(ChatModelResponseContext context) {
        var last = context.chatRequest().messages().getLast();
        String read = "";
        if (last instanceof UserMessage u) {
            read = u.singleText().replaceAll("\\s+", " ");
        } else if (last instanceof ToolExecutionResultMessage r) {
            read = "The tool " + r.toolName() + " answered " + r.text();
        }
        var answer = context.chatResponse().aiMessage();
        String wrote = answer.hasToolExecutionRequests()
                ? "please call the tool " + answer.toolExecutionRequests().getFirst().name() + " "
                        + answer.toolExecutionRequests().getFirst().arguments()
                : answer.text().replaceAll("\\s+", " ");
        var tokens = context.chatResponse().tokenUsage();
        System.out.println("  [" + tokens.inputTokenCount() + " in, " + tokens.outputTokenCount() + " out] "
                + (read.length() > 60 ? read.substring(0, 60) + "..." : read));
        System.out.println("    -> " + wrote);
    }
}
