package com.setu;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.service.AiServices;

/** Setu with tools: it can ask Java for fares and dates instead of guessing. */
public final class Desk {

    private Desk() {
    }

    // TODO (task tools_in_service): this Assistant has no tools, so the model must guess fares and dates.
    //   Give it the tools that this method receives.
    public static Assistant assistant(ChatModel model, RailTools tools) {
        return AiServices.create(Assistant.class, model);
    }
}
