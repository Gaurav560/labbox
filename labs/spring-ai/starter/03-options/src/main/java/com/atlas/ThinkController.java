package com.atlas;

import com.openai.models.completions.CompletionUsage;
import com.openai.models.completions.CompletionUsage.CompletionTokensDetails;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** A sum from the ticket counter, asked with more or less thinking. Given code for the step "A model that thinks first". */
@RestController
public class ThinkController {

    /** The answer, the tokens the model wrote, how many of them were hidden thoughts, and the time it took. */
    public record Thought(String answer, int completionTokens, long hiddenTokens, long millis) {}

    private static final String FAMILY = """
            Adults pay 120 rupees, children from 5 to 15 pay 60, children under 5 enter free.
            The planetarium costs 80 rupees extra for every visitor of any age.
            Two adults and three children aged 14, 6 and 3 want to see both. What do they pay together?
            """;

    private final ChatClient chat;

    public ThinkController(ChatClient.Builder builder) {
        this.chat = builder.build();
    }

    /** GET /ask/think?effort=low: the family's question. form=... says how the answer should look. */
    @GetMapping("/ask/think")
    public Thought think(@RequestParam(defaultValue = "none") String effort,
                         @RequestParam(defaultValue = "Answer with the number only.") String form) {
        long start = System.nanoTime();
        ChatResponse response = chat.prompt()
                .user(FAMILY + form)
                .options(OpenAiChatOptions.builder().reasoningEffort(effort))
                .call()
                .chatResponse();
        long millis = (System.nanoTime() - start) / 1_000_000;
        Usage usage = response.getMetadata().getUsage();
        return new Thought(response.getResult().getOutput().getText(), usage.getCompletionTokens(), hidden(usage), millis);
    }

    /** Hidden thoughts are a detail of OpenAI's receipt, so they are read from the provider's own object. */
    private long hidden(Usage usage) {
        return usage.getNativeUsage() instanceof CompletionUsage receipt
                ? receipt.completionTokensDetails().flatMap(CompletionTokensDetails::reasoningTokens).orElse(0L)
                : 0L;
    }
}
