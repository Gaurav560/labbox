package com.setu;

import dev.langchain4j.model.openai.OpenAiTokenCountEstimator;

/** Models read tokens, not words. This uses the same tokenizer as gpt-6-luna, offline. */
public final class Tokens {

    static final OpenAiTokenCountEstimator ESTIMATOR = new OpenAiTokenCountEstimator("gpt-6-luna");

    private Tokens() {
    }

    // TODO (task count_tokens): how many tokens the course's model reads in this text (ask ESTIMATOR).
    public static int count(String text) {
        return 0;
    }
}
