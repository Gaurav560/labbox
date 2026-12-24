package com.setu;

import java.util.ArrayList;
import java.util.List;

import dev.langchain4j.data.document.Metadata;
import dev.langchain4j.data.embedding.Embedding;
import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.model.openai.OpenAiEmbeddingModel;
import dev.langchain4j.store.embedding.EmbeddingMatch;
import dev.langchain4j.store.embedding.EmbeddingSearchRequest;
import dev.langchain4j.store.embedding.EmbeddingStore;
import dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore;

/** An embedding store: vectors, with the text and metadata they came from, searchable by meaning. */
public final class Store {

    private Store() {
    }

    /** OpenAI's text-embedding-3-small behind the gateway (alias ai-embed): 1,536 numbers per text. */
    public static EmbeddingModel embeddingModel(String baseUrl, String apiKey) {
        return OpenAiEmbeddingModel.builder()
                .baseUrl(baseUrl)
                .apiKey(apiKey)
                .modelName("ai-embed")
                .build();
    }

    // TODO (task store_cards): the store comes back empty. Put every card in it: the card's text as a segment that also
    //   carries the card's title and type as metadata (keys "title" and "type"), together with the embedding of
    //   that segment. The search in the next task shows people the title, so the metadata must be there.
    //
    public static EmbeddingStore<TextSegment> load(EmbeddingModel model, List<Cards.Card> cards) {
        return new InMemoryEmbeddingStore<>();
    }

    // TODO (task search_store): return the titles of the cards closest in meaning to the question, best first: at most
    //   max of them, and only cards that score at least 0.7. The title of a match is in its segment's
    //   metadata.
    public static List<String> search(EmbeddingStore<TextSegment> store, EmbeddingModel model, String question, int max) {
        return new ArrayList<>();
    }
}
