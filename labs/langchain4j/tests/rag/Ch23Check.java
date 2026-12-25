package com.setu.check;

import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Rag;

import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.model.openai.OpenAiEmbeddingModel;
import dev.langchain4j.store.embedding.EmbeddingSearchRequest;
import dev.langchain4j.store.embedding.EmbeddingStore;

class Ch23Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    static EmbeddingModel embed() {
        return OpenAiEmbeddingModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-embed").build();
    }

    /** The words of a text, so that pieces can be compared with their file however the splitter treats line ends. */
    static List<String> words(String text) {
        return java.util.Arrays.stream(text.split("[^\\p{L}\\p{N}]+")).filter(w -> !w.isEmpty()).toList();
    }

    /** How many characters the end of one piece shares with the beginning of the other. */
    static int shared(String a, String b) {
        for (int n = Math.min(a.length(), b.length()) - 1; n > 0; n--) if (a.regionMatches(a.length() - n, b, 0, n)) return n;
        return 0;
    }

    @Test
    void ingestRules() {
        R.task("ingest_rules", () -> {
            EmbeddingModel model = embed();
            EmbeddingStore<TextSegment> store = Rag.ingest(model, Path.of("docs"));
            var all = store.search(EmbeddingSearchRequest.builder().queryEmbedding(model.embed("instrument").content()).maxResults(50).minScore(0.0).build()).matches();
            if (all.isEmpty()) {
                R.fail("ingest_rules", "The store is empty. Load the documents of the folder, and give them to an EmbeddingStoreIngestor that knows your store and the embedding model.");
                return;
            }
            int longest = all.stream().mapToInt(m -> m.embedded().text().length()).max().orElse(0);
            if (longest > 300) {
                R.fail("ingest_rules", all.size() <= 5
                        ? "The store has " + all.size() + " pieces, one for each file: the documents were not split. Give the ingestor a document splitter."
                        : "The documents were split, but the pieces are too long. A piece may have at most 300 characters.",
                        "pieces of at most 300 characters", all.size() + " pieces, the longest with " + longest + " characters");
                return;
            }
            String top = all.get(0).embedded().text();
            if (!top.contains("Musical instruments")) {
                R.fail("ingest_rules", "The closest piece to \"instrument\" should come from luggage.txt.", "Musical instruments up to 1.5 metres ...", top);
                return;
            }
            String file = all.get(0).embedded().metadata().getString("file_name");
            if (!"luggage.txt".equals(file)) {
                R.fail("ingest_rules", "Each piece should remember its file (metadata file_name): load the documents with FileSystemDocumentLoader.", "luggage.txt", String.valueOf(file));
                return;
            }
            var pieces = all.stream().map(m -> m.embedded()).toList();
            long different = pieces.stream().map(p -> p.metadata().getString("file_name") + p.text()).distinct().count();
            if (different < pieces.size()) {
                R.fail("ingest_rules", "The same pieces are in the store more than once: the documents were indexed twice. A search then finds one rule twice, and leaves another out. Every embedding costs money too: ingest the documents once.",
                        different + " pieces", pieces.size() + " pieces");
                return;
            }
            for (Path doc : java.nio.file.Files.list(Path.of("docs")).sorted().toList()) {
                String name = doc.getFileName().toString();
                var mine = pieces.stream().filter(p -> name.equals(p.metadata().getString("file_name"))).map(TextSegment::text).toList();
                var stored = mine.stream().flatMap(p -> words(p).stream()).collect(java.util.stream.Collectors.toSet());
                // A short line is a heading: whoever leaves pieces that short out loses no rule.
                String rules = java.nio.file.Files.readString(doc).lines().filter(l -> l.strip().length() > 30).collect(java.util.stream.Collectors.joining("\n"));
                var lost = words(rules).stream().filter(w -> !stored.contains(w)).toList();
                if (!lost.isEmpty()) {
                    R.fail("ingest_rules", "A part of " + name + " is not in the store, so nobody can ever find it. Every document must be split, and every piece of it stored, not only the first.",
                            "the whole of " + name, "missing: " + String.join(" ", lost.subList(0, Math.min(8, lost.size()))) + " ...");
                    return;
                }
                for (String a : mine) for (String b : mine) {
                    if (a != b && shared(a, b) > 30) {
                        R.fail("ingest_rules", "Two neighbouring pieces of " + name + " share " + shared(a, b) + " characters. Up to 30 are enough to keep a sentence together; more makes the store larger, and one rule fills several places of a search.",
                                "at most 30 characters", shared(a, b) + " characters: " + b.substring(0, Math.min(60, b.length())).replace("\n", " ") + "...");
                        return;
                    }
                }
            }
            // Another folder: the store must hold the files of the folder that the method was given.
            Path other = java.nio.file.Files.createTempDirectory("rules");
            java.nio.file.Files.writeString(other.resolve("cloakroom.txt"), "The cloakroom at Pune station is open from 6 to 22.");
            java.nio.file.Files.writeString(other.resolve("porters.txt"), "Porters wear a blue shirt.");
            var files = Rag.ingest(model, other).search(EmbeddingSearchRequest.builder().queryEmbedding(model.embed("instrument").content()).maxResults(50).minScore(0.0).build()).matches()
                    .stream().map(m -> String.valueOf(m.embedded().metadata().getString("file_name"))).distinct().sorted().toList();
            if (!List.of("cloakroom.txt", "porters.txt").equals(files)) {
                R.fail("ingest_rules", "The five rule files are stored well. But for another folder with two files, the store holds other files. Load the documents of the parameter folder, not of a fixed one.", "[cloakroom.txt, porters.txt]", files.toString());
                return;
            }
            R.pass("ingest_rules", "Five documents loaded, split into pieces, embedded and stored, each piece knowing its file: the indexing half of RAG.");
        });
    }

    @Test
    void ragAnswer() {
        R.task("rag_answer", () -> {
            EmbeddingModel model = embed();
            EmbeddingStore<TextSegment> store = new dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore<>();
            dev.langchain4j.store.embedding.EmbeddingStoreIngestor.builder()
                    .documentSplitter(dev.langchain4j.data.document.splitter.DocumentSplitters.recursive(300, 30))
                    .embeddingModel(model).embeddingStore(store).build()
                    .ingest(dev.langchain4j.data.document.loader.FileSystemDocumentLoader.loadDocuments(Path.of("docs"), new dev.langchain4j.data.document.parser.TextDocumentParser()));
            // A rule that stands in no file of docs/: it can come only from the store that assistant receives.
            TextSegment own = TextSegment.from("A musical instrument longer than 1.5 metres needs a ticket of Rs 77.");
            store.add(model.embed(own).content(), own);
            FAKE.reset();
            FAKE.answer("Yes, instruments up to 1.5 metres travel free.");
            var chat = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            String got = Rag.assistant(chat, store, model).chat("Can I bring a musical instrument?");
            List<String> users = FakeOpenAi.texts(FAKE.chat(-1), "user");
            String user = users.isEmpty() ? "" : users.get(users.size() - 1);
            if (!user.contains("Musical instruments up to 1.5 metres")) {
                R.fail("rag_answer", "The model got the question without the rules. Build the Assistant with a content retriever (the method retriever makes one), so the closest pieces travel with the question.",
                        "the question plus the luggage rules", user.length() > 160 ? user.substring(0, 160) + "..." : user);
                return;
            }
            if (!user.contains("Rs 77")) {
                R.fail("rag_answer", "The question came with rules, but not from the store that the method was given: a rule that is only in that store is missing. Use the parameter store. To index the documents again costs money every time.",
                        "... needs a ticket of Rs 77 ...", user.length() > 160 ? user.substring(0, 160) + "..." : user);
                return;
            }
            if (user.contains("Small pets travel") && user.contains("wheelchair") && user.contains("full refund")) {
                R.fail("rag_answer", "The whole rule book went to the model, not only the closest pieces. Every question would then pay for every rule. The method retriever picks the three pieces that fit: give it to the builder.",
                        "the closest pieces", user.length() + " characters");
                return;
            }
            // A query transformer (the lesson's "Go deeper") lets the model reword the question for the search: one more call, but no second answer.
            if (FAKE.answers() > 1) {
                R.fail("rag_answer", "For one question the model was called " + FAKE.answers() + " times, and every call costs money. Ask the assistant once.", "1 call", FAKE.answers() + " calls");
                return;
            }
            if (!"Yes, instruments up to 1.5 metres travel free.".equals(got)) {
                R.fail("rag_answer", "chat(...) should return the model's answer.", "Yes, instruments up to 1.5 metres travel free.", String.valueOf(got));
                return;
            }
            R.pass("rag_answer", "Retrieval, then generation: the question went to the model with the railway's own rules attached."
                    + (FAKE.chatRequests.size() > 1 ? " One thing to keep an eye on: for each question the model is first asked to reword it for the search, and you pay for that call too. Keep it only if the right pieces are found more often." : ""));
        });
    }
}
