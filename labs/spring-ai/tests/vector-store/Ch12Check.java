package com.atlas.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import com.atlas.CardLoader;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.DefaultApplicationArguments;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.core.io.ClassPathResource;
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

    @Autowired
    ApplicationContext context;

    /** The lines without the front part of a log line: its date has a 12 in it every December. */
    static List<String> lines(String output) {
        return output.lines().map(l -> l.replaceFirst("^.*? : ", "")).toList();
    }

    /**
     * The museum adds a thirteenth card: the learner's loader runs once more, with a store that only counts. Gives back its line when that
     * still says 12, so the number was typed in by hand; or null (also when this cannot be tried).
     */
    String stillTwelve(CapturedOutput output) throws Exception {
        AtomicInteger stored = new AtomicInteger();
        VectorStore counting = (VectorStore) Proxy.newProxyInstance(getClass().getClassLoader(), new Class<?>[] {VectorStore.class}, (proxy, method, args) -> {
            if (method.getName().equals("add")) stored.addAndGet(((List<?>) args[0]).size());
            else if (method.isDefault()) return InvocationHandler.invokeDefault(proxy, method, args);
            return method.getReturnType() == List.class ? List.of() : null;
        });
        Path card = new ClassPathResource("exhibits").getFile().toPath().resolve("one-card-more.md");
        int before = output.getAll().length();
        try {
            Files.writeString(card, "# One card more\n\nA card of the check.");
            Constructor<?> c = CardLoader.class.getDeclaredConstructors()[0];
            c.setAccessible(true);
            Object loader = c.newInstance(Arrays.stream(c.getParameterTypes()).map(t -> t == VectorStore.class ? counting : context.getBean(t)).toArray());
            ((ApplicationRunner) loader).run(new DefaultApplicationArguments());
        } catch (Exception | LinkageError e) {
            return null;
        } finally {
            Files.deleteIfExists(card);
        }
        List<String> said = lines(output.getAll().substring(before));
        return stored.get() != 13 || said.stream().anyMatch(l -> l.matches(".*\\b13\\b.*")) ? null : said.stream().filter(l -> l.matches(".*\\b12\\b.*")).findFirst().orElse(null);
    }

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
            long embedded = AI.embeddingRequests.stream().filter(r -> r.contains("15 metre steel wire")).count();
            if (embedded > 1) {
                R.fail("add_documents", "the cards are in the store, but the pendulum card alone was embedded " + embedded + " times at the start, and every embedding costs time and money. Add the list once, after the loop that fills it.", "1 time", embedded + " times");
                return;
            }
            String typed = stillTwelve(output);
            if (typed != null) {
                R.fail("add_documents", "the 12 cards are in the store, and your line is there. But its number is typed in by hand: we gave the museum a thirteenth card, and the line still said 12. Take the number from the list, then it stays right.", "a line with 13", typed);
                return;
            }
            String quiet = lines(output.getAll()).stream().noneMatch(l -> l.matches(".*\\b12\\b.*"))
                    ? " (One thing is missing: no line with the number of cards was printed at the start. It is for you: it tells you when a search makes sense.)" : "";
            R.pass("add_documents", "12 cards in the store, each embedded as it was added, each knowing its file." + quiet);
        });
    }

    /** A question for which the threshold decides. Among its chunks (the best 5 at most) one has a similarity between lo and hi; words of the fake model's own list make it. Null if there is none. */
    String between(double lo, double hi) {
        String[] words = FakeOpenAi.WORDS;
        for (int set = 1; set < 1 << words.length; set++) {
            var some = new StringBuilder("Something about");
            for (int i = 0; i < words.length; i++) if ((set >> i & 1) == 1) some.append(' ').append(words[i]);
            var best = store.similaritySearch(SearchRequest.builder().query(some.toString()).topK(5).similarityThreshold(0.01).build());
            if (best.stream().anyMatch(d -> d.getScore() > lo && d.getScore() < hi)) return some.toString();
        }
        return null;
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
            // The same search made here: as many cards, with the same scores.
            String above = between(0.505, 0.58), below = between(0.42, 0.495);  // questions with a card just good enough, and just too far away
            for (String[] a : new String[][]{{"Where is the pendulum?", "2"}, {above == null ? "Which gallery?" : above, "5"}, {below == null ? "Which gallery?" : below, "5"}, {"Is there a planetarium show?", "3"}}) {
                var expected = store.similaritySearch(SearchRequest.builder().query(a[0]).topK(Integer.parseInt(a[1])).similarityThreshold(0.5).build());
                JsonNode got = JSON.readTree(call("/search", "q", a[0], "k", a[1]));
                boolean same = got.size() == expected.size();
                for (int i = 0; same && i < expected.size(); i++) same = Math.abs(got.get(i).path("score").asDouble() - expected.get(i).getScore()) < 1e-6;
                if (same || got.size() > Integer.parseInt(a[1])) continue;
                var want = expected.stream().map(d -> d.getMetadata().get("file") + " " + String.format("%.2f", d.getScore())).toList();
                var have = new java.util.ArrayList<String>();
                for (JsonNode h : got) have.add(h.path("file").asString("") + " " + String.format("%.2f", h.path("score").asDouble()));
                R.fail("search_cards", "for \"" + a[0] + "\" (k=" + a[1] + ") the store has other cards than you give back. " + (got.size() < expected.size() ? "A card with a similarity of 0.5 or more is missing: is the threshold exactly 0.5?" : got.size() > expected.size() ? "A card with a similarity below 0.5 came along: is the threshold exactly 0.5?" : "Does the question q go into the search, and do the best cards come first?"), want.toString(), have.toString());
                return;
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
