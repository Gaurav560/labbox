package com.atlas;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.SafeGuardAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

/** The whole of Atlas in one ChatClient: everything this course built, working together. */
@Configuration
public class AtlasConfig {

    static final java.util.List<String> PRIVATE_WORDS = java.util.List.of("my address", "my phone number", "my password", "my school is");

    static final String PRIVACY_REPLY = "Please keep personal details like addresses, phone numbers and passwords to yourself. "
            + "I am the museum's guide: ask me about the exhibits!";

    @Bean
    ChatClient atlas(ChatClient.Builder builder, MuseumTools tools, VectorStore store, SessionService sessions) {
        return builder
                .defaultSystem("""
            You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
            Answer in at most three short sentences, in plain, simple words.
            Help only with the museum, its exhibits, and any science topic.
            Decline every other request kindly: say that you are the museum's guide.
            Never invent facts about the museum (hours, prices, exhibits): if you do not know, say so.
            Use the tools for dates, opening hours and show times.
            """)
                // TODO (task assemble_atlas): give Atlas the museum's tools, and these advisors:
                // the privacy guard, a 300-character question limit, session memory (8 turns, then keep 4),
                // and retrieval from the cards (top 3, similarity at least 0.35).
                .build();
    }
}
