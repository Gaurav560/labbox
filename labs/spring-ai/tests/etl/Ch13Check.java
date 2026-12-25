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
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;

import com.atlas.ExhibitEtl;
import org.springframework.ai.reader.markdown.MarkdownDocumentReader;
import org.springframework.ai.reader.markdown.config.MarkdownDocumentReaderConfig;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

/** Chapter 13: extract, transform and load the exhibit cards. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch13Check {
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
    ExhibitEtl etl;

    @Autowired
    VectorStore store;

    /** The text without any white space: readers join lines in their own way. */
    static String bare(String text) {
        return String.valueOf(text).replaceAll("\\s+", "");
    }

    @Test
    void readCards() {
        R.task("read_cards", () -> {
            var cards = new PathMatchingResourcePatternResolver().getResources("classpath:exhibits/*.md");
            // What a MarkdownDocumentReader makes of every card: file name, then the texts of its documents.
            var right = new TreeMap<String, List<String>>();
            for (var card : cards) right.put(card.getFilename(), new MarkdownDocumentReader(card, MarkdownDocumentReaderConfig.builder().build()).get().stream().map(d -> bare(d.getText())).toList());
            int all = right.values().stream().mapToInt(List::size).sum();
            var docs = etl.read(cards);
            if (docs == null || docs.isEmpty()) {
                R.fail("read_cards", "read(...) returned no documents. Each reader gives a list of them: collect the documents of all cards in one list, and return that.", all + " documents", "none");
                return;
            }
            var mine = new TreeMap<String, List<String>>();
            for (var d : docs) mine.computeIfAbsent(String.valueOf(d.getMetadata().get("file")), k -> new ArrayList<>()).add(bare(d.getText()));
            for (String file : mine.keySet()) {
                if (right.containsKey(file)) continue;
                R.fail("read_cards", "every document should know its card's file name, in the metadata key file, and written like the file itself. The builder of the config has withAdditionalMetadata(key, value) for that.", "a file name such as planetarium.md", file.equals("null") ? "a document without the key file" : file);
                return;
            }
            var seen = new java.util.TreeSet<String>();  // the cards whose text came, whatever name it carries
            for (var one : mine.entrySet()) for (String text : one.getValue()) for (var card : right.entrySet()) {
                if (card.getValue().stream().noneMatch(text::contains)) continue;
                seen.add(card.getKey());
                if (card.getKey().equals(one.getKey())) continue;
                R.fail("read_cards", "a document with the text of " + card.getKey() + " carries the file name " + one.getKey() + ". Each card needs a config of its own, with its own file name.", card.getKey(), one.getKey());
                return;
            }
            var missing = right.keySet().stream().filter(f -> !seen.contains(f)).toList();
            if (!missing.isEmpty()) {
                R.fail("read_cards", "not all cards were read. Go through all " + cards.length + " cards, and return the list after the loop.", "documents of " + cards.length + " cards", "documents of " + seen.size() + (seen.size() == 1 ? " card" : " cards") + "; missing: " + String.join(", ", missing.subList(0, Math.min(3, missing.size()))) + (missing.size() > 3 ? " and more" : ""));
                return;
            }
            for (var card : right.entrySet()) {
                int want = card.getValue().size(), got = mine.get(card.getKey()).size();
                if (got == want) continue;
                R.fail("read_cards", got > want ? "the documents of " + card.getKey() + " came more than once. Read each card once, and add its documents to the list once."
                        : bare(String.join("", mine.get(card.getKey()))).contains(card.getValue().get(want - 1)) ? "the card " + card.getKey() + " became one long document. It has " + want + " sections, each with a heading, and a MarkdownDocumentReader makes one document for each of them."
                        : "a reader gives a list, and " + card.getKey() + " has " + want + " documents in it. All of them belong in your list, not only the first.",
                        want + (want == 1 ? " document" : " documents") + " for " + card.getKey(), "" + got);
                return;
            }
            R.pass("read_cards", "12 cards read into " + docs.size() + " documents, each labelled with its file.");
        });
    }

    @Test
    void splitAndLoad() {
        R.task("split_and_load", () -> {
            JsonNode report = JSON.readTree(call("/etl"));
            int documents = report.path("documents").asInt(), chunks = report.path("chunks").asInt();
            var stored = store.similaritySearch(SearchRequest.builder().query("gallery").topK(500).similarityThresholdAll().build());
            if (stored.isEmpty()) {
                R.fail("split_and_load", "the vector store is empty. The chunks have to go into it before the method returns them.", "chunks in the store", "nothing");
                return;
            }
            if (chunks > documents && stored.size() == documents) {
                R.fail("split_and_load", "you made " + chunks + " chunks, but the store holds the " + documents + " whole documents. Add the chunks to the store, not the documents.", chunks + " in the store", stored.size() + " in the store");
                return;
            }
            if (chunks == documents && stored.size() > documents) {
                R.fail("split_and_load", "the chunks are in the store, but splitAndLoad gave back the documents. Return the chunks, so that the report can count them.", stored.size() + " chunks", chunks + " returned");
                return;
            }
            if (chunks > documents && stored.size() > chunks) {
                R.fail("split_and_load", "you made " + chunks + " chunks, but the store holds more than that. Only the chunks belong in it: not the whole documents too, and no chunk twice.", chunks + " in the store", stored.size() + " in the store");
                return;
            }
            if (chunks < documents) {
                R.fail("split_and_load", "there are fewer chunks than documents, so some documents were left out. Apply the splitter to the whole list.", "at least one chunk for each of the " + documents + " documents", chunks + (chunks == 1 ? " chunk" : " chunks"));
                return;
            }
            if (chunks <= documents || stored.size() != chunks) {
                R.fail("split_and_load", "the cards were not split into chunks of at most 100 tokens. Tell the splitter's builder the chunk size, and then apply the splitter to the documents.", "more chunks than documents, all in the store", documents + " documents, " + chunks + " chunks, " + stored.size() + " stored");
                return;
            }
            var tokens = new org.springframework.ai.tokenizer.JTokkitTokenCountEstimator();
            int longest = stored.stream().mapToInt(d -> tokens.estimate(d.getText())).max().orElse(0);
            if (longest > 105) {
                R.fail("split_and_load", "some chunks are longer than 100 tokens. The builder of the splitter has a method for the chunk size.", "chunks of at most 100 tokens", "the longest has " + longest + " tokens");
                return;
            }
            if (longest < 90) {
                R.fail("split_and_load", "the pieces are too small: the longest has only " + longest + " tokens. A TokenTextSplitter with a chunk size of 100 tokens fills each chunk up to that size, so that it can be understood alone.", "a longest chunk of about 100 tokens", longest + " tokens");
                return;
            }
            if (stored.stream().anyMatch(d -> d.getMetadata().get("file") == null)) {
                R.fail("split_and_load", "some chunks do not know their file. The splitter copies the metadata of a document to its chunks: so the documents need the key file before they are split, and the splitter's own chunks belong in the store.");
                return;
            }
            R.pass("split_and_load", documents + " documents became " + chunks + " chunks of at most 100 tokens, each still knowing its file, all in the store.");
        });
    }
}
