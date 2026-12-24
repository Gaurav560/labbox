package com.setu.check;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.store.embedding.EmbeddingSearchRequest;
import dev.langchain4j.store.embedding.EmbeddingStore;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@SpringBootTest
@AutoConfigureMockMvc
class Ch30Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("langchain4j.open-ai.chat-model.base-url", FAKE::baseUrl);
        r.add("langchain4j.open-ai.chat-model.api-key", () -> "check-key");
        r.add("langchain4j.open-ai.embedding-model.base-url", FAKE::baseUrl);
        r.add("langchain4j.open-ai.embedding-model.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Autowired
    ApplicationContext context;

    @Autowired
    MockMvc mvc;

    /** The reply as JSON; null when it is empty or plain text (what an endpoint that returns a String sends). */
    static JsonNode json(String reply) {
        if (reply.isBlank()) return null;
        try {
            return JSON.readTree(reply);
        } catch (JacksonException e) {
            return null;
        }
    }

    @Test
    void rulesStore() {
        R.task("rules_store", () -> {
            @SuppressWarnings("unchecked")
            EmbeddingStore<TextSegment> store = context.getBean("rulesStore", EmbeddingStore.class);
            EmbeddingModel model = context.getBean(EmbeddingModel.class);
            var matches = store.search(EmbeddingSearchRequest.builder()
                    .queryEmbedding(model.embed("Can I take my bicycle?").content()).maxResults(3).minScore(0.7).build()).matches();
            if (matches.isEmpty()) {
                R.fail("rules_store", "The rule book store is empty. Load the documents of the resources folder \"rules\", and let an EmbeddingStoreIngestor put them in the store you return.");
                return;
            }
            String file = matches.get(0).embedded().metadata().getString("file_name");
            if (!"luggage.txt".equals(file)) {
                R.fail("rules_store", "A bicycle question should find the luggage rules first.", "luggage.txt", String.valueOf(file));
                return;
            }
            var all = store.search(EmbeddingSearchRequest.builder()
                    .queryEmbedding(model.embed("refund").content()).maxResults(100).minScore(0.0).build()).matches();
            int longest = all.stream().mapToInt(m -> m.embedded().text().length()).max().orElse(0);
            if (longest > 300) {
                R.fail("rules_store", all.size() <= 5
                        ? "The rule book is in the store, but in " + all.size() + " whole files: it was not split. Give the ingestor a document splitter, as in chapter 23."
                        : "The rule book was split, but the pieces are too long. A piece may have at most 300 characters.",
                        "pieces of at most 300 characters", all.size() + " pieces, the longest with " + longest + " characters");
                return;
            }
            R.pass("rules_store", "The rule book is indexed once, at start-up, and the bicycle question finds the luggage rules.");
        });
    }

    /** The file of each piece the app's own retriever finds for a question, best first (a file can come more than once). */
    List<String> filesFor(String question) {
        return context.getBean(dev.langchain4j.rag.content.retriever.ContentRetriever.class)
                .retrieve(dev.langchain4j.rag.query.Query.from(question)).stream()
                .map(c -> c.textSegment().metadata().getString("file_name")).toList();
    }

    @Test
    void answerWithSources() {
        R.task("answer_with_sources", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("Yes, bicycles travel in the guard's van for Rs 60.");
            org.springframework.mock.web.MockHttpServletResponse res;
            try {
                res = mvc.perform(post("/chat").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"passenger\": \"meera\", \"message\": \"Can I take my bicycle?\"}")).andReturn().getResponse();
            } catch (jakarta.servlet.ServletException e) {
                String why = String.valueOf(e.getMessage()).lines().findFirst().orElse("");
                R.fail("answer_with_sources", why.contains("'passenger'")
                        ? "Your method ran, but the passenger was null: Spring did not read the ChatRequest from the JSON. Tell it with @RequestBody in front of the parameter."
                        : "Your method was called and stopped with an error.", "{\"passenger\":\"meera\",\"answer\":\"...\",\"sources\":[\"luggage.txt\"]}", why);
                return;
            }
            if (res.getStatus() == 404 || res.getStatus() == 405) {
                R.fail("answer_with_sources", "POST /chat answered " + res.getStatus() + ": SetuController has no method for it yet. Add one that takes a ChatRequest from the request body, and map it to POST /chat.", "200", String.valueOf(res.getStatus()));
                return;
            }
            if (res.getStatus() != 200) {
                R.fail("answer_with_sources", "POST /chat answered " + res.getStatus() + ".", "200", String.valueOf(res.getStatus()));
                return;
            }
            JsonNode body = json(res.getContentAsString());
            if (body == null) {
                R.fail("answer_with_sources", res.getContentAsString().isBlank()
                        ? "POST /chat answered with nothing: the reply is empty. Return a ChatReply with the passenger, the answer and the sources."
                        : "POST /chat answered with plain text, not with JSON. Return a ChatReply with the passenger, the answer and the sources, and Spring turns it into JSON.",
                        "{\"passenger\":\"meera\",\"answer\":\"...\",\"sources\":[\"luggage.txt\"]}", res.getContentAsString());
                return;
            }
            if (!"Yes, bicycles travel in the guard's van for Rs 60.".equals(body.path("answer").asString())) {
                R.fail("answer_with_sources", "The answer should be the model's text: the content of the Result.", "Yes, bicycles travel in the guard's van for Rs 60.", res.getContentAsString());
                return;
            }
            if (!"meera".equals(body.path("passenger").asString())) {
                R.fail("answer_with_sources", "The answer is there, but the reply does not say who asked. Its first field is the passenger of the request.", "meera", res.getContentAsString());
                return;
            }
            if (FakeOpenAi.texts(FAKE.chat(-1), "user").stream().noneMatch(t -> t.contains("Can I take my bicycle?"))) {
                R.fail("answer_with_sources", FakeOpenAi.texts(FAKE.chat(-1), "user").stream().anyMatch(t -> t.startsWith("meera"))
                        ? "Setu got the passenger's name as the message: the two arguments are swapped. The passenger comes first, then the message."
                        : "The endpoint should pass the passenger's message to Setu.", "Can I take my bicycle?", FakeOpenAi.texts(FAKE.chat(-1), "user").toString());
                return;
            }
            List<String> sources = new java.util.ArrayList<>();
            body.path("sources").forEach(s -> sources.add(s.asString()));
            List<String> found = filesFor("Can I take my bicycle?");
            if (found.isEmpty()) {
                R.fail("answer_with_sources", "The endpoint answers, but the rule book is still empty, so there are no sources to show. Finish the task rules_store first, then press Check again.");
                return;
            }
            if (!sources.contains("luggage.txt")) {
                R.fail("answer_with_sources", "The sources should list the file each retrieved piece came from. A piece is a text segment, and its metadata has the \"file_name\".",
                        found.toString(), sources.toString());
                return;
            }
            String user = String.join(" ", FakeOpenAi.texts(FAKE.chat(-1), "user"));
            if (!user.contains("guard's van")) {
                R.fail("answer_with_sources", "The rule book was not sent to the model with the question. Keep the rulesRetriever bean, and let @AiService wire it.");
                return;
            }
            // Several pieces of refunds.txt answer this question: the file must still be listed once.
            var refund = mvc.perform(post("/chat").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"passenger\": \"ravi\", \"message\": \"How do I get a refund?\"}")).andReturn().getResponse();
            List<String> got = new java.util.ArrayList<>();
            JsonNode second = json(refund.getContentAsString());
            if (second != null) second.path("sources").forEach(s -> got.add(s.asString()));
            List<String> want = filesFor("How do I get a refund?").stream().distinct().toList();
            if (got.size() != got.stream().distinct().count()) {
                R.fail("answer_with_sources", "Several pieces came from the same file, and the file is listed once for each piece. A passenger should see each file only once.", want.toString(), got.toString());
                return;
            }
            if (!new java.util.TreeSet<>(want).equals(new java.util.TreeSet<>(got))) {
                R.fail("answer_with_sources", "The sources should be the files of all the pieces that retrieval found, each file once.", want.toString(), got.toString());
                return;
            }
            R.pass("answer_with_sources", "Setu in production: tools, memory, guardrails, a listener and the rule book, and every answer says where it came from.");
        });
    }
}
