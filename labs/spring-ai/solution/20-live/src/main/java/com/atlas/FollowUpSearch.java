package com.atlas;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/** The search for visitors who go on talking: "What did India find on the Moon?", and then "And when did it land there?". */
@Configuration
public class FollowUpSearch {

    @Bean
    Advisor cardSearch(ChatModel model, VectorStore store) {
        return RetrievalAugmentationAdvisor.builder()
                // Before the search: one full question, made from the conversation and the new message. The small call that
                // writes it needs an empty ChatClient, without Atlas's rules, tools, memory and guards.
                .queryTransformers(CompressionQueryTransformer.builder()
                        .chatClientBuilder(ChatClient.builder(model))
                        .build())
                .documentRetriever(VectorStoreDocumentRetriever.builder()
                        .vectorStore(store)
                        .topK(3)
                        .similarityThreshold(0.35)
                        .build())
                // No card is close enough: the question goes on alone, because a tool may know the answer.
                .queryAugmenter(ContextualQueryAugmenter.builder()
                        .allowEmptyContext(true)
                        .build())
                .build();
    }
}
