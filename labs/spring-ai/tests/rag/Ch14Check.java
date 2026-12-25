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
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

/** Chapter 14: retrieval-augmented generation, with sources. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch14Check {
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

    static final String WIRE = "How long is the wire of the Foucault pendulum?";
    static final String ROBOT = "Do you have a robot?";
    static final String TICKET = "Which show in the planetarium needs a ticket?";

    List<Document> search(String q, int k, double threshold) {
        return store.similaritySearch(SearchRequest.builder().query(q).topK(k).similarityThreshold(threshold).build());
    }

    /** The stored chunks that travelled to the model with this question. */
    List<Document> sentWith(String q) throws Exception {
        AI.reset();
        AI.script = b -> FakeOpenAi.Reply.text("The wire is 15 metres long.");
        call("/ask", "q", q);
        String user = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user"));
        return search("gallery", 500, 0).stream().filter(d -> user.contains(d.getText())).toList();
    }

    /** A question for which the threshold decides. Among its chunks (the best 3 at most) one has a similarity between lo and hi; words of the fake model's own list make it. Null if there is none. */
    String between(double lo, double hi) {
        String[] words = FakeOpenAi.WORDS;
        for (int set = 1; set < 1 << words.length; set++) {
            var some = new StringBuilder("Something about");
            for (int i = 0; i < words.length; i++) if ((set >> i & 1) == 1) some.append(' ').append(words[i]);
            var best = store.similaritySearch(SearchRequest.builder().query(some.toString()).topK(3).similarityThreshold(0.01).build());
            if (best.stream().anyMatch(d -> d.getScore() > lo && d.getScore() < hi)) return some.toString();
        }
        return null;
    }

    static List<String> files(List<Document> chunks) {
        return chunks.stream().map(d -> String.valueOf(d.getMetadata().get("file"))).distinct().toList();
    }

    @Test
    void ragAnswer() {
        R.task("rag_answer", () -> {
            List<Document> sent = sentWith(WIRE);
            if (!sent.isEmpty() && sent.stream().noneMatch(d -> d.getText().contains("15 metre steel wire"))) {
                R.fail("rag_answer", "a part of the pendulum card came along, but not the part with the length of its wire. The 3 closest chunks should travel with every question, not " + (sent.size() == 1 ? "only one" : "" + sent.size()) + ": look at topK.", "3 chunks, one with the wire", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
                return;
            }
            if (sent.stream().noneMatch(d -> d.getText().contains("15 metre steel wire"))) {
                R.fail("rag_answer", "the question reached the model without the pendulum card. Give the ChatClient a QuestionAnswerAdvisor that is built on the vector store.", "the question and the text of the pendulum card", sent.isEmpty() ? "the question alone" : "chunks of " + files(sent));
                return;
            }
            String user = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user")), wire = "15 metre steel wire";
            if (user.indexOf(wire) != user.lastIndexOf(wire)) {
                R.fail("rag_answer", "the text of the pendulum card stands twice in the request, and you pay for it twice. One QuestionAnswerAdvisor on the ChatClient is enough.", "the card once", "the card twice");
                return;
            }
            String system = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            if (!system.contains("You are Atlas")) {
                R.fail("rag_answer", "the cards come along, but Atlas's system prompt is gone. A second defaultSystem(...) or a .system(...) takes the place of the first: leave it out.", "You are Atlas, ...", system.isEmpty() ? "no system message" : system);
                return;
            }
            sent = sentWith(ROBOT);
            if (!sent.isEmpty()) {
                R.fail("rag_answer", "no card is about robots, but \"" + ROBOT + "\" still took " + sent.size() + " chunks along. Leave out every chunk with a similarity below 0.35: the search request has a threshold for that.", "no chunk", "chunks of " + files(sent));
                return;
            }
            sent = sentWith("Which gallery?");
            if (sent.size() != 3) {
                R.fail("rag_answer", "nearly every card is close to the question \"Which gallery?\", and only the 3 closest chunks should travel with it.", "3 chunks", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
                return;
            }
            // One question whose third chunk is just good enough, and one whose chunk is just too far away.
            for (double[] range : new double[][]{{0.352, 0.42}, {0.28, 0.345}}) {
                String border = between(range[0], range[1]);
                if (border == null) continue;
                int expected = search(border, 3, 0.35).size();
                sent = sentWith(border);
                if (sent.size() == expected) continue;
                R.fail("rag_answer", (sent.size() < expected ? "a chunk with a similarity just above 0.35 was left out." : "a chunk with a similarity just below 0.35 came along.") + " Look at the threshold again: it should be 0.35.", expected + (expected == 1 ? " chunk" : " chunks") + " for \"" + border + "\"", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
                return;
            }
            R.pass("rag_answer", "The pendulum card travelled with the pendulum question, and a question about robots took no card along: Atlas now answers from the museum's own facts.");
        });
    }

    @Test
    void citeSources() {
        R.task("cite_sources", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text("The wire is 15 metres long.");
            JsonNode r = JSON.readTree(call("/ask/sourced", "q", WIRE));
            if (!"The wire is 15 metres long.".equals(r.path("answer").asString(""))) {
                R.fail("cite_sources", "the answer field should hold the model's answer.", "The wire is 15 metres long.", r.path("answer").asString(""));
                return;
            }
            if (r.path("sources").isEmpty() && !String.join(" ", FakeOpenAi.texts(AI.chat(-1), "user")).contains("15 metre steel wire")) {
                R.fail("cite_sources", "Atlas does not search the cards yet, so there are no sources to show. Do the rag_answer task first.", "[\"foucault-pendulum.md\"]", r.path("sources").toString());
                return;
            }
            if (!r.path("sources").toString().contains("foucault-pendulum.md")) {
                R.fail("cite_sources", "the sources should name the files of the chunks that the advisor retrieved. The advisor leaves them in the context of the ChatClientResponse.", "[\"foucault-pendulum.md\"]", r.path("sources").toString());
                return;
            }
            if (AI.chatRequests.size() != 1) {
                R.fail("cite_sources", "one question called the model " + AI.chatRequests.size() + " times. That costs double, and the sources may belong to another answer than the text. Take both from one and the same response.", "1 call to the model", AI.chatRequests.size() + " calls");
                return;
            }
            List<String> got = new ArrayList<>();
            for (JsonNode s : JSON.readTree(call("/ask/sourced", "q", TICKET)).path("sources")) got.add(s.asString(""));
            List<String> expected = files(search(TICKET, 3, 0.35));
            if (got.size() != Set.copyOf(got).size()) {
                R.fail("cite_sources", "one card gave two chunks, and now its file stands in the list twice. Keep each file once.", expected.toString(), got.toString());
                return;
            }
            if (!Set.copyOf(got).equals(Set.copyOf(expected))) {
                R.fail("cite_sources", "for \"" + TICKET + "\" the sources are not the files of the retrieved chunks.", expected.toString(), got.toString());
                return;
            }
            JsonNode none = JSON.readTree(call("/ask/sourced", "q", ROBOT)).path("sources");
            if (!none.isArray() || !none.isEmpty()) {
                R.fail("cite_sources", "no card is about robots, so the answer to \"" + ROBOT + "\" should have an empty list of sources.", "[]", none.toString());
                return;
            }
            R.pass("cite_sources", "Every answer now names its cards, each file once: a visitor (or a curator) can check where it came from.");
        });
    }
}
