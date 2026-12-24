package com.setu;

import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.listener.ChatModelListener;
import dev.langchain4j.model.chat.listener.ChatModelResponseContext;

/** Prints every model call, the first words of its prompt and then its answer, so you can follow the agents at work. */
public class Trace implements ChatModelListener {

    @Override
    public void onResponse(ChatModelResponseContext context) {
        var messages = context.chatRequest().messages();
        if (messages.getLast() instanceof UserMessage u) {
            String text = u.singleText().replace("\n", " ");
            System.out.println("  [model call] " + (text.length() > 60 ? text.substring(0, 60) + "..." : text));
            System.out.println("    -> " + context.chatResponse().aiMessage().text());
        }
    }
}
