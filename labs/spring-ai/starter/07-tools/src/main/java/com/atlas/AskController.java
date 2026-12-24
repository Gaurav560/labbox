package com.atlas;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Atlas answers visitors' questions, and can look up facts with the museum's tools. */
@RestController
public class AskController {

    private final ChatClient chat;
    private final MuseumTools tools;

    public AskController(ChatClient.Builder builder, MuseumTools tools) {
        this.chat = builder
                .defaultSystem("""
            You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
            Answer in at most three short sentences, in plain, simple words.
            Help only with the museum, its exhibits, and any science topic.
            Decline every other request kindly: say that you are the museum's guide.
            Never invent facts about the museum (hours, prices, exhibits): if you do not know, say so.
            """)
                .build();
        this.tools = tools;
    }

    @GetMapping("/ask")
    public String ask(@RequestParam String q) {
        return chat.prompt()
                .user(q)
                // TODO (task opening_hours_tool): offer the model the museum's tools here.
                .call()
                .content();
    }
}
