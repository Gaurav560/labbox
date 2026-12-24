package com.setu;

import dev.langchain4j.model.openai.OpenAiTokenCountEstimator;

/** Models read tokens, not words. This uses the same tokenizer as gpt-6-luna, offline. */
public final class Tokens {

    static final OpenAiTokenCountEstimator ESTIMATOR = new OpenAiTokenCountEstimator("gpt-6-luna");

    private Tokens() {
    }

    /** How many tokens the model's tokenizer makes of this text. */
    public static int count(String text) {
        return ESTIMATOR.estimateTokenCountInText(text);
    }
}
