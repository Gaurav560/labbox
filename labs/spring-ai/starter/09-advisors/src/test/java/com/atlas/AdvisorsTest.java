package com.atlas;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.DefaultUsage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Tests both advisors with a model made of a few lines of Java: no gateway, no tokens, no waiting. */
class AdvisorsTest {

    /** Everything the fake model was asked. */
    private final List<Prompt> sent = new ArrayList<>();

    /** It remembers the prompt, always says the same, and always claims 100 tokens in and 20 out. */
    private final ChatModel fakeModel = prompt -> {
        sent.add(prompt);
        return new ChatResponse(
                List.of(new Generation(new AssistantMessage("We open at ten."))),
                ChatResponseMetadata.builder().usage(new DefaultUsage(100, 20)).build());
    };

    @Test
    void theMeterCountsCallsAndTokens() {
        UsageAdvisor meter = new UsageAdvisor();
        ChatClient chat = ChatClient.builder(fakeModel).defaultAdvisors(meter).build();

        chat.prompt().user("When do you open?").call().content();
        chat.prompt().user("And on Sunday?").call().content();

        assertEquals(2, meter.calls());
        assertEquals(240, meter.tokens());
    }

    @Test
    void theLanguageJoinsTheRules() {
        String system = systemMessageFor("Marathi");

        assertTrue(system.startsWith("You are Atlas."), "the rules are still there: " + system);
        assertTrue(system.contains("Marathi"), "the language is named: " + system);
    }

    @Test
    void withoutALanguageNothingChanges() {
        assertEquals("You are Atlas.", systemMessageFor(null));
    }

    /** Asks one question, with or without a language, and returns the system message that reached the model. */
    private String systemMessageFor(String language) {
        ChatClient chat = ChatClient.builder(fakeModel).defaultSystem("You are Atlas.").build();
        chat.prompt()
                .user("When do you open?")
                .advisors(a -> {
                    a.advisors(new LanguageAdvisor());
                    if (language != null) {
                        a.param(LanguageAdvisor.LANGUAGE, language);
                    }
                })
                .call()
                .content();
        return sent.getLast().getSystemMessage().getText();
    }
}
