package com.atlas;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** When the model fails: a second model answers, and after that a kind sentence. Given code for the step "A second model, and a kind sentence". */
@RestController
public class SafeController {

    static final String RULES = """
            You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
            Answer in at most three short sentences, in plain, simple words.
            """;

    static final String SORRY = "I cannot answer just now. Please ask at the front desk, or try again in a few minutes.";

    private final ChatClient first;
    private final ChatClient second;

    public SafeController(ChatClient.Builder builder,
                          @Value("${atlas.second.base-url:${OPENAI_BASE_URL:https://api.openai.com/v1}}") String baseUrl,
                          @Value("${atlas.second.api-key:${OPENAI_API_KEY:none}}") String apiKey,
                          @Value("${atlas.second.model:lab-chat}") String model) {
        this.first = builder.defaultSystem(RULES).build();
        // The second model has its own address, key, name and patience. The rules are the same.
        OpenAiChatOptions options = OpenAiChatOptions.builder()
                .baseUrl(baseUrl)
                .apiKey(apiKey)
                .model(model)
                .maxRetries(1)
                .build();
        this.second = ChatClient.builder(OpenAiChatModel.builder().options(options).build())
                .defaultSystem(RULES)
                .build();
    }

    /** GET /ask/safe?q=... asks the first model, then the second. If both fail, the visitor gets a sentence, not an error page. */
    @GetMapping("/ask/safe")
    public ResponseEntity<String> ask(@RequestParam String q) {
        for (ChatClient model : List.of(first, second)) {
            try {
                return ResponseEntity.ok(model.prompt().user(q).call().content());
            } catch (RuntimeException e) {
                System.out.println("  a model failed: " + e.getMessage());
            }
        }
        return ResponseEntity.status(503).body(SORRY);
    }
}
