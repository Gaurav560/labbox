package com.setu;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import dev.langchain4j.data.document.Document;
import dev.langchain4j.data.document.loader.ClassPathDocumentLoader;
import dev.langchain4j.data.document.parser.TextDocumentParser;
import dev.langchain4j.data.document.splitter.DocumentSplitters;
import dev.langchain4j.data.segment.TextSegment;
import dev.langchain4j.model.embedding.EmbeddingModel;
import dev.langchain4j.rag.content.retriever.ContentRetriever;
import dev.langchain4j.rag.content.retriever.EmbeddingStoreContentRetriever;
import dev.langchain4j.store.embedding.EmbeddingStore;
import dev.langchain4j.store.embedding.EmbeddingStoreIngestor;
import dev.langchain4j.store.embedding.inmemory.InMemoryEmbeddingStore;

/** Setu's knowledge: the rule book in src/main/resources/rules, indexed once when the app starts. */
@Configuration
public class KnowledgeConfig {

    // TODO (task rules_store): the rule book is empty. Fill it when the app starts, as in chapter 23: pieces of at most 300
    //   characters, up to 30 of overlap. One thing is new: the files are inside the app, in the resources folder
    //   "rules", so a different loader reads them. The classes you need are imported above. Return the store
    //   when it is full.
    @Bean
    EmbeddingStore<TextSegment> rulesStore(EmbeddingModel embeddingModel) {
        return new InMemoryEmbeddingStore<>();
    }

    /**
     * The only ContentRetriever bean, so every @AiService uses it. Its threshold is lower than chapter 23's 0.7: for "Can I
     * bring my dog?" the pets rules score only 0.687.
     */
    @Bean
    ContentRetriever rulesRetriever(EmbeddingStore<TextSegment> rulesStore, EmbeddingModel embeddingModel) {
        return EmbeddingStoreContentRetriever.builder()
                .embeddingStore(rulesStore)
                .embeddingModel(embeddingModel)
                .maxResults(3)
                .minScore(0.65)
                .build();
    }
}
