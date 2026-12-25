package com.atlas.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

/** Chapter 12: cards in a vector store, and search with topK and a threshold. */
@ExtendWith(OutputCaptureExtension.class)
@SpringBootTest
@AutoConfigureMockMvc
class Ch12Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    MockMvc mvc;

    String call(String path, String... params) throws Exception {
        var req = get(path);
        for (int i = 0; i + 1 < params.length; i += 2) req = req.param(params[i], params[i + 1]);
        return mvc.perform(req).andReturn().getResponse().getContentAsString();
    }

    @Autowired
    VectorStore store;

    @Test
    void addDocuments(CapturedOutput output) {
        R.task("add_documents", () -> {
            var all = store.similaritySearch(SearchRequest.builder().query("gallery").topK(100).similarityThresholdAll().build());
            if (all.isEmpty()) {
                R.fail("add_documents", "the vector store is empty after start-up. In CardLoader.run, add the documents to the store.");
                return;
            }
            long withFile = all.stream().filter(d -> String.valueOf(d.getMetadata().get("file")).endsWith(".md")).count();
            if (all.size() != 12 || withFile != 12) {
                R.fail("add_documents", "the store should hold the 12 exhibit cards, each with its file name.", "12 cards", all.size() + " documents, " + withFile + " with a file");
                return;
            }
            String quiet = output.getAll().lines().map(l -> l.replaceFirst("^.*? : ", "")).noneMatch(l -> l.matches(".*\\b12\\b.*"))
                    ? " (One thing is missing: no line with the number of cards was printed at the start. It is for you: it tells you when a search makes sense.)" : "";
            R.pass("add_documents", "12 cards in the store, each embedded as it was added, each knowing its file." + quiet);
        });
    }

    @Test
    void searchCards() {
        R.task("search_cards", () -> {
            int cards = store.similaritySearch(SearchRequest.builder().query("gallery").topK(100).similarityThresholdAll().build()).size();
            if (cards < 12) {
                R.fail("search_cards", (cards == 0 ? "the vector store is empty" : "the vector store holds only " + cards + " of the 12 cards") + ", so no search can find the right one. Do the task add_documents first.", "12 cards in the store", cards + (cards == 1 ? " card" : " cards"));
                return;
            }
            JsonNode hits = JSON.readTree(call("/search", "q", "Where is the pendulum?", "k", "2"));
            if (!hits.isArray() || hits.isEmpty()) {
                R.fail("search_cards", "GET /search found nothing. Ask the store with store.similaritySearch(SearchRequest.builder()...).", "the pendulum card first", hits.toString());
                return;
            }
            if (!"foucault-pendulum.md".equals(hits.get(0).path("file").asString(""))) {
                R.fail("search_cards", "the best match should come first.", "foucault-pendulum.md", hits.get(0).path("file").asString(""));
                return;
            }
            // A question about five things at once: one card is similar enough (0.56), two others reach only 0.42.
            JsonNode mixed = JSON.readTree(call("/search", "q", "Has the dinosaur robot a ticket for the planetarium pendulum hours?", "k", "5"));
            for (JsonNode found : new JsonNode[] {hits, mixed}) {
                for (JsonNode h : found) {
                    if (h.path("score").asDouble() < 0.5) {
                        R.fail("search_cards", "a weak match came back. Leave out every card with a similarity below 0.5: the request has a similarityThreshold for that.", "only cards with 0.50 or more", h.path("file").asString("") + " with " + String.format("%.2f", h.path("score").asDouble()));
                        return;
                    }
                }
            }
            if (hits.size() > 2) {
                R.fail("search_cards", "k=2 asked for at most two cards. Use topK(k).", "at most 2", hits.size() + " cards");
                return;
            }
            int one = JSON.readTree(call("/search", "q", "Which gallery?", "k", "1")).size();
            int four = JSON.readTree(call("/search", "q", "Which gallery?", "k", "4")).size();
            if (one != 1 || four != 4) {
                R.fail("search_cards", "the number of results should follow the parameter k of the request.", "1 card for k=1, 4 cards for k=4", one + " for k=1, " + four + " for k=4");
                return;
            }
            R.pass("search_cards", "The pendulum card came first, with a score of " + String.format("%.2f", hits.get(0).path("score").asDouble()) + ", and nothing weak came with it.");
        });
    }
}
