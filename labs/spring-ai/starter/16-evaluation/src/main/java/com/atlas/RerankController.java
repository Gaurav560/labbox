package com.atlas;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Re-ranking: the store finds six candidates, and the model picks the ones that can answer the question. Given code for "Idea 3" of the lesson. */
@RestController
public class RerankController {

    /** The numbers of the passages that help, the best one first. */
    public record Choice(List<Integer> best) {}

    /** The candidates of the search, and what the model kept of them. */
    public record Reranked(List<String> candidates, List<String> kept) {}

    private final VectorStore store;
    private final ChatClient reader;

    public RerankController(VectorStore store, ChatClient.Builder builder) {
        this.store = store;
        this.reader = builder
                .defaultSystem("""
                        You get a question and numbered passages from a museum's cards.
                        Choose the passages that help to answer the question, the best one first, at most three.
                        If no passage helps, choose none.
                        """)
                .build();
    }

    /** GET /search/rerank?q=... no threshold: the model decides what is good enough. */
    @GetMapping("/search/rerank")
    public Reranked search(@RequestParam String q) {
        List<Document> candidates = store.similaritySearch(SearchRequest.builder().query(q).topK(6).build());
        StringBuilder passages = new StringBuilder();
        for (int i = 0; i < candidates.size(); i++) {
            passages.append(i).append(": ").append(candidates.get(i).getText()).append("\n\n");
        }
        Choice choice = reader.prompt()
                .user("Question: " + q + "\n\nPassages:\n" + passages)
                .call()
                .entity(Choice.class);
        List<Document> kept = choice.best().stream()
                .filter(i -> i >= 0 && i < candidates.size())
                .map(candidates::get)
                .toList();
        return new Reranked(candidates.stream().map(RerankController::label).toList(), kept.stream().map(RerankController::label).toList());
    }

    private static String label(Document d) {
        return "%.2f  %s: %s".formatted(d.getScore(), d.getMetadata().get("file"), d.getText().substring(0, Math.min(60, d.getText().length())));
    }
}
