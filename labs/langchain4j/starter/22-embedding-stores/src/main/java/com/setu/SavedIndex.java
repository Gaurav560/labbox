package com.setu;

import java.nio.file.Files;
import java.nio.file.Path;

import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore;

/**
 * The cards' index, kept in a file. Run it twice:  mvn -q compile exec:java -Dexec.mainClass=com.setu.SavedIndex
 * The first run embeds the cards and saves the store. The second run reads the file.
 */
public class SavedIndex {

    static final Path FILE = Path.of("cards-index.json");

    public static void main(String[] args) {
        EmbeddingModel model = Store.embeddingModel(System.getenv("OPENAI_BASE_URL"), System.getenv("OPENAI_API_KEY"));
        long start = System.nanoTime();
        InMemoryEmbeddingStore<TextSegment> store;
        if (Files.exists(FILE)) {
            store = InMemoryEmbeddingStore.fromFile(FILE);
            System.out.println("read " + store.size() + " cards from " + FILE + since(start));
        } else {
            store = (InMemoryEmbeddingStore<TextSegment>) Store.load(model, Cards.ALL);
            if (store.isEmpty()) {
                System.out.println("The store is empty: finish the task store_cards first.");
                return;
            }
            System.out.println("embedded " + store.size() + " cards" + since(start));
            store.serializeToFile(FILE);
        }
        String question = "Can I take my bicycle?";
        System.out.println(question + " -> " + Store.search(store, model, question, 2));
    }

    static String since(long start) {
        return String.format(" in %.2f seconds", (System.nanoTime() - start) / 1e9);
    }
}
