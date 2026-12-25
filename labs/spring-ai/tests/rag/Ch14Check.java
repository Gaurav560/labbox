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

    static List<String> files(List<Document> chunks) {
        return chunks.stream().map(d -> String.valueOf(d.getMetadata().get("file"))).distinct().toList();
    }

    @Test
    void ragAnswer() {
        R.task("rag_answer", () -> {
            List<Document> sent = sentWith(WIRE);
            if (sent.stream().noneMatch(d -> d.getText().contains("15 metre steel wire"))) {
                R.fail("rag_answer", "the question reached the model without the pendulum card. Give the ChatClient a QuestionAnswerAdvisor that is built on the vector store.", "the question and the text of the pendulum card", sent.isEmpty() ? "the question alone" : "chunks of " + files(sent));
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
            String mixed = "Has the dinosaur robot a ticket for the planetarium pendulum hours?";
            int expected = search(mixed, 3, 0.35).size();
            sent = sentWith(mixed);
            if (sent.size() != expected) {
                R.fail("rag_answer", "some chunks with a similarity of 0.35 or more were left out. Look at the threshold again: it should be 0.35.", expected + " chunks for a question about many things", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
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
