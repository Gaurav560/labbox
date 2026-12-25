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
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("Yes, instruments up to 1.5 metres travel free.");
            var chat = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            String got = Rag.assistant(chat, store, model).chat("Can I bring a musical instrument?");
            List<String> users = FakeOpenAi.texts(FAKE.chat(-1), "user");
            String user = users.isEmpty() ? "" : users.get(users.size() - 1);
            if (!user.contains("Musical instruments up to 1.5 metres")) {
                R.fail("rag_answer", "The model got the question without the rules. Build the Assistant with a content retriever (the method retriever makes one), so the closest pieces travel with the question.",
                        "the question plus the luggage rules", user.length() > 160 ? user.substring(0, 160) + "..." : user);
                return;
            }
            if (!"Yes, instruments up to 1.5 metres travel free.".equals(got)) {
                R.fail("rag_answer", "chat(...) should return the model's answer.", "Yes, instruments up to 1.5 metres travel free.", String.valueOf(got));
                return;
            }
            R.pass("rag_answer", "Retrieval, then generation: the question went to the model with the railway's own rules attached.");
        });
    }
}
