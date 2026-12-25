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
            var all = store.search(EmbeddingSearchRequest.builder()
                    .queryEmbedding(model.embed("refund").content()).maxResults(200).minScore(0.0).build()).matches();
            if (all.isEmpty()) {
                R.fail("rules_store", "The rule book store is empty. Load the documents of the resources folder \"rules\", and let an EmbeddingStoreIngestor put them in the store you return.");
                return;
            }
            if (all.stream().anyMatch(m -> m.embedded() == null)) {
                R.fail("rules_store", "The store holds " + all.size() + " embeddings, but not the texts that they belong to, so a search finds nothing to read. Add each embedding together with its TextSegment.");
                return;
            }
            var metadata = all.stream().map(m -> m.embedded().metadata()).toList();
            if (metadata.stream().anyMatch(d -> d.getString("file_name") == null)) {
                R.fail("rules_store", "The pieces do not know which file they come from, so Setu could not name a source. The loader and the splitter put the name into the metadata, as \"file_name\": take their segments as they are, or hand on the metadata.",
                        "metadata file_name=luggage.txt, ...", metadata.stream().filter(d -> d.getString("file_name") == null).findFirst().get().toMap().toString());
                return;
            }
            var disk = metadata.stream().map(d -> d.getString("absolute_directory_path")).filter(java.util.Objects::nonNull).findFirst();
            if (disk.isPresent()) {
                R.fail("rules_store", "The rule book was read from a folder on the disk. In your lab that works; but after a build the app is one file, on a computer without that folder, and it would not start. Read the files from inside the app: ClassPathDocumentLoader and the folder \"rules\".",
                        "the resources folder rules", disk.get());
                return;
            }
            List<String> files;
            try (var list = java.nio.file.Files.list(java.nio.file.Path.of("src/main/resources/rules"))) {
                files = list.filter(java.nio.file.Files::isRegularFile).map(p -> p.getFileName().toString()).sorted().toList();
            }
            var found = new java.util.TreeSet<>(metadata.stream().map(d -> d.getString("file_name")).toList());
            if (!found.containsAll(files)) {
                R.fail("rules_store", "The rule book has " + files.size() + " files, but the store has pieces of only " + found.size() + ". Load the whole folder \"rules\".", files.toString(), found.toString());
                return;
            }
            int longest = all.stream().mapToInt(m -> m.embedded().text().length()).max().orElse(0);
            if (longest > 300) {
                R.fail("rules_store", all.size() <= 5
                        ? "The rule book is in the store, but in " + all.size() + " whole files: it was not split. Give the ingestor a document splitter, as in chapter 23."
                        : "The rule book was split, but the pieces are too long. A piece may have at most 300 characters.",
                        "pieces of at most 300 characters", all.size() + " pieces, the longest with " + longest + " characters");
                return;
            }
            long different = all.stream().map(m -> m.embedded().metadata().getString("file_name") + m.embedded().text()).distinct().count();
            if (different < all.size()) {
                R.fail("rules_store", "The same pieces are in the store more than once: the rule book was indexed twice. A search then finds one rule twice, and leaves another out. Every embedding costs money too: ingest the documents once.",
                        different + " pieces", all.size() + " pieces");
                return;
            }
            var matches = store.search(EmbeddingSearchRequest.builder()
                    .queryEmbedding(model.embed("Can I take my bicycle?").content()).maxResults(3).minScore(0.7).build()).matches();
            String file = matches.isEmpty() ? "nothing" : matches.get(0).embedded().metadata().getString("file_name");
            if (!"luggage.txt".equals(file)) {
                R.fail("rules_store", "The pieces are there, but \"Can I take my bicycle?\" does not find the luggage rules first. Each piece must be stored with the embedding of its own text, made with the embeddingModel that the method receives.", "luggage.txt", file);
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

    /** One message to POST /chat. */
    org.springframework.mock.web.MockHttpServletResponse ask(String passenger, String message) throws Exception {
        return mvc.perform(post("/chat").contentType(MediaType.APPLICATION_JSON)
                .content(JSON.writeValueAsString(java.util.Map.of("passenger", passenger, "message", message)))).andReturn().getResponse();
    }

    @Test
    void answerWithSources() {
        R.task("answer_with_sources", () -> {
            FAKE.reset();
            FAKE.answer("Yes, bicycles travel in the guard's van for Rs 60.");
            org.springframework.mock.web.MockHttpServletResponse res;
            try {
                res = ask("meera", "Can I take my bicycle?");
            } catch (jakarta.servlet.ServletException e) {
                String why = String.valueOf(e.getMessage()).lines().findFirst().orElse("");
                R.fail("answer_with_sources", why.contains("'passenger'")
                        ? "Your method ran, but the passenger was null: Spring did not read the ChatRequest from the JSON. Tell it with @RequestBody in front of the parameter."
                        : "Your method was called and stopped with an error.", "{\"passenger\":\"meera\",\"answer\":\"...\",\"sources\":[\"luggage.txt\"]}", why);
                return;
            }
            if (res.getStatus() == 405) {
                R.fail("answer_with_sources", "POST /chat answered 405: SetuController has a method for /chat, but not for POST. The website sends a body, so map your method with @PostMapping.", "200", "405");
                return;
            }
            if (res.getStatus() == 404) {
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
                R.fail("answer_with_sources", !body.has("answer") ? "The reply has no field \"answer\". Return a ChatReply: the passenger, the text of the result, and the sources." : "The answer should be the model's text: the content of the Result.", "Yes, bicycles travel in the guard's van for Rs 60.", res.getContentAsString());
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
            // A question that a query transformer has written out first ("Go deeper") is one more call, but no second answer.
            if (FAKE.answers() != 1) {
                R.fail("answer_with_sources", "One message of the passenger went to the model " + FAKE.answers() + " times. Every call costs money, and the second answer can be another one than the first. Call setu.chat(...) once, keep its Result in a variable, and take the text and the sources from it.",
                        "1 call", FAKE.answers() + " calls");
                return;
            }
            List<String> sources = new java.util.ArrayList<>();
            body.path("sources").forEach(s -> sources.add(s.isNull() ? "null" : s.asString()));
            List<String> found = filesFor("Can I take my bicycle?");
            if (found.isEmpty()) {
                R.fail("answer_with_sources", "The endpoint answers, but the rule book is still empty, so there are no sources to show. Finish the task rules_store first, then press Check again.");
                return;
            }
            if (!sources.contains("luggage.txt")) {
                R.fail("answer_with_sources", sources.contains("null") ? "The sources are null: a piece has no metadata under the name that you asked for. The loader stored the file's name as \"file_name\"."
                        : sources.size() == 1 && sources.get(0).contains("luggage.txt") ? "The sources came as one text. Each file is an element of its own in the list."
                        : "The sources should list the file each retrieved piece came from. A piece is a text segment, and its metadata has the \"file_name\".",
                        JSON.writeValueAsString(found.stream().distinct().toList()), JSON.writeValueAsString(body.path("sources")));
                return;
            }
            String user = String.join(" ", FakeOpenAi.texts(FAKE.chat(-1), "user"));
            if (!user.contains("guard's van")) {
                R.fail("answer_with_sources", "The rule book was not sent to the model with the question. Keep the rulesRetriever bean, and let @AiService wire it.");
                return;
            }
            // Several pieces of refunds.txt answer this question: the file must still be listed once.
            var refund = ask("ravi-" + System.nanoTime(), "How do I get a refund?");   // somebody new, also for an app whose conversations stay
            if (FAKE.lastChat().contains("Can I take my bicycle?")) {
                R.fail("answer_with_sources", "Ravi's request carried Meera's message, so both share one conversation, and a passenger can read what another one asked. Give Setu the passenger from the request as the memory id.",
                        "a request with Ravi's message only", "Meera's question in Ravi's request");
                return;
            }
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
            // What the app does on a bad day must still work: the guardrail's 400 without a call, and ModelErrors' 503.
            FAKE.reset();
            var tooLong = ask("devi", "Tell me everything. ".repeat(20));
            if (tooLong.getStatus() != 400 || FAKE.answers() > 0) {
                R.fail("answer_with_sources", "The answers are right, but a message of 400 characters should get the status 400 and the text of `refused`. The guardrail throws an InputGuardrailException: let it out of your method, and `refused` answers.",
                        "400 " + "{\"error\":\"That question is too long for me. ...\"}", tooLong.getStatus() + " " + tooLong.getContentAsString());
                return;
            }
            FAKE.script = b -> FakeOpenAi.Reply.error(401, "wrong key");
            var broken = ask("devi", "Can I take my bicycle?");
            if (broken.getStatus() != 503) {
                R.fail("answer_with_sources", "The answers are right, but when the model fails, the passenger should get the status 503 and one kind sentence. That is what ModelErrors does with the exception: let it out of your method.",
                        "503 {\"message\":\"Setu cannot answer at the moment. ...\"}", broken.getStatus() + " " + broken.getContentAsString());
                return;
            }
            // A question that no rule fits: an empty list, not null.
            FAKE.reset();
            FAKE.unrelated = "waterfall";
            JsonNode none = json(ask("anil", "Which waterfall is the highest?").getContentAsString());
            if (none == null || !none.path("sources").isArray()) {
                R.fail("answer_with_sources", "When no rule was found, the reply should have an empty list of sources: the website goes through the list, and null breaks it.", "\"sources\": []", none == null ? "no reply" : "\"sources\": " + none.path("sources"));
                return;
            }
            R.pass("answer_with_sources", "Setu in production: tools, memory, guardrails, a listener and the rule book, and every answer says where it came from.");
        });
    }
}
