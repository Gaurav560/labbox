package com.atlas;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Writes the label under an exhibit: once from words alone, once with two examples. Given code for the step "Show it an example". */
@RestController
public class LabelController {

    private static final String RULES = """
            You write the label under an exhibit of a science museum.
            Be short, clear and playful, and make visitors curious.
            """;

    private final ChatClient chat;

    public LabelController(ChatClient.Builder builder) {
        this.chat = builder.defaultSystem(RULES).build();
    }

    /** GET /label/words?exhibit=Solar tree: the style is only described. */
    @GetMapping("/label/words")
    public String words(@RequestParam String exhibit) {
        return chat.prompt()
                .user(exhibit)
                .call()
                .content();
    }

    /** GET /label/examples?exhibit=Solar tree: the same rules, and two labels that hang in the museum already. */
    @GetMapping("/label/examples")
    public String examples(@RequestParam String exhibit) {
        return chat.prompt()
                .messages(
                        new UserMessage("Prism room"),
                        new AssistantMessage("White light goes in, a rainbow comes out. Which colour bends the most?"),
                        new UserMessage("Whispering dishes"),
                        new AssistantMessage("Two dishes, fifteen metres apart. Can your friend hear you whisper?"))
                .user(exhibit)
                .call()
                .content();
    }
}
