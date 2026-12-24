package com.atlas;

import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Says how close two sentences are in meaning, with the cosine that you wrote in Similarity.java. */
@RestController
public class AlikeController {

    private final EmbeddingModel embeddings;

    public AlikeController(EmbeddingModel embeddings) {
        this.embeddings = embeddings;
    }

    /** GET /alike?a=...&b=... the cosine similarity of the two sentences. */
    @GetMapping("/alike")
    public String alike(@RequestParam String a, @RequestParam String b) {
        List<float[]> vectors = embeddings.embed(List.of(a, b));
        return "%.3f".formatted(Similarity.cosine(vectors.get(0), vectors.get(1)));
    }
}
