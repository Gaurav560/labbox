package com.atlas.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import com.atlas.Similarity;

/** Chapter 11: cosine similarity, and the nearest exhibit by meaning. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch11Check {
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

    /** Which slip gives this number? (a and b have different lengths in the case where the slips show.) */
    static String why(float[] a, float[] b, double got) {
        double dot = 0, squaresA = 0, squaresB = 0;
        for (int i = 0; i < a.length; i++) {
            dot += a[i] * b[i];
            squaresA += a[i] * a[i];
            squaresB += b[i] * b[i];
        }
        double lengthA = Math.sqrt(squaresA), lengthB = Math.sqrt(squaresB);
        if (Math.abs(got - dot) < 1e-3) return "That is the dot product alone. Divide it by both lengths.";
        if (Math.abs(got - dot / lengthA * lengthB) < 1e-3) return "That number comes out when the brackets are missing: Java then divides by the first length and multiplies by the second. Put the product of the two lengths in brackets.";
        if (Math.abs(got - dot / (squaresA * squaresB)) < 1e-3 || Math.abs(got - dot / (lengthA * squaresB)) < 1e-3 || Math.abs(got - dot / (squaresA * lengthB)) < 1e-3) return "A square root is missing: a length is the square root of the sum of the squares.";
        return "Divide the dot product by both lengths (a length is the square root of the sum of the squares).";
    }

    @Test
    void cosineSimilarity() {
        R.task("cosine_similarity", () -> {
            float[][][] cases = {{{1, 0}, {1, 0}}, {{1, 0}, {0, 1}}, {{1, 2, 3}, {2, 4, 6}}, {{1, 0}, {-1, 0}}, {{0.3f, 0.4f, 0.5f}, {0.5f, 0.1f, 0.2f}}};
            double[] want = {1, 0, 1, -1, 0.7487828};
            for (int i = 0; i < cases.length; i++) {
                double got = Similarity.cosine(cases[i][0], cases[i][1]);
                if (!(Math.abs(got - want[i]) <= 1e-4)) {
                    R.fail("cosine_similarity", "cosine(" + java.util.Arrays.toString(cases[i][0]) + ", " + java.util.Arrays.toString(cases[i][1]) + ") should be " + String.format("%.4f", want[i]) + ", and you return " + String.format("%.4f", got) + ". " + why(cases[i][0], cases[i][1], got), String.format("%.4f", want[i]), String.format("%.4f", got));
                    return;
                }
            }
            R.pass("cosine_similarity", "Same direction 1, unrelated 0, opposite -1, and a real case right to four decimals.");
        });
    }

    @Test
    void nearestExhibit() {
        R.task("nearest_exhibit", () -> {
            String atStart = String.join(" ", AI.embeddingRequests);  // whoever embeds the exhibits once, when the app starts, has done it by now
            AI.reset();
            String dino = call("/nearest", "q", "Tell me about the dinosaur");
            int requests = AI.embeddingRequests.size();
            String dome = call("/nearest", "q", "Is there a planetarium show?");
            if (AI.embeddingRequests.isEmpty()) {
                R.fail("nearest_exhibit", "GET /nearest never asked the embedding model for anything. Embed the question and the descriptions with embeddings.embed(...).", "Rajasaurus", dino);
                return;
            }
            if (dino.contains("Rajasaurus") && !"Rajasaurus".equals(dino)) {
                R.fail("nearest_exhibit", "the right exhibit, but the answer should be its name alone.", "Rajasaurus", dino);
                return;
            }
            if (!"Rajasaurus".equals(dino) || !"Planetarium dome".equals(dome)) {
                if (!(Math.abs(Similarity.cosine(new float[]{1, 2}, new float[]{2, 4}) - 1) < 1e-4)) {
                    R.fail("nearest_exhibit", "the nearest exhibit cannot be found before Similarity.cosine is right: it gives " + Similarity.cosine(new float[]{1, 2}, new float[]{2, 4}) + " for (1, 2) and (2, 4). Do the cosine_similarity task first.", "Rajasaurus, Planetarium dome", dino + ", " + dome);
                    return;
                }
                R.fail("nearest_exhibit", "the nearest exhibit was not the most similar one. Compare the question's vector with each description's using Similarity.cosine, and keep the highest.", "Rajasaurus, Planetarium dome", dino + ", " + dome);
                return;
            }
            String sent = atStart + " " + String.join(" ", AI.embeddingRequests);
            if (!sent.contains("Rajasaurus") || !sent.contains("horned")) {
                R.fail("nearest_exhibit", "the right exhibit, but the embedding model should read each exhibit's name together with its description.", "Rajasaurus: The skull of a horned ...", sent.contains("horned") ? "only the descriptions" : "only the names");
                return;
            }
            if (requests > 2) {
                R.fail("nearest_exhibit", "the right exhibit, but one question took " + requests + " requests to the embedding model. embed(...) also takes a List of texts: send all six exhibits in one request.", "2 requests at most", requests + " requests");
                return;
            }
            R.pass("nearest_exhibit", "A dinosaur question found Rajasaurus, a show question found the planetarium: search by meaning, with numbers."
                    + (atStart.contains("horned") ? " And your app embeds the exhibits only once, when it starts: a vector store, in the next chapter, works the same way." : ""));
        });
    }
}
