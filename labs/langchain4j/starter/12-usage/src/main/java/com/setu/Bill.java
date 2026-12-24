package com.setu;

import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.output.TokenUsage;

/** Every answer comes with a receipt: how many tokens went in and came out. */
public final class Bill {

    /** gpt-6-luna's price, in US dollars per million tokens (OpenAI's price list, December 2026). */
    static final double INPUT_PER_MILLION = 0.10;
    static final double OUTPUT_PER_MILLION = 0.50;

    /** What one answer used. */
    public record Usage(int inputTokens, int outputTokens) {
    }

    private Bill() {
    }

    // TODO (task token_usage): the server counted the tokens of this answer. Return its two counts, input and output,
    //   as a Usage.
    public static Usage usage(ChatResponse response) {
        return new Usage(0, 0);
    }

    // TODO (task answer_cost): what did this usage cost, in US dollars? Input and output tokens have different prices,
    //   and both prices are for a million tokens.
    public static double dollars(Usage usage) {
        return 0;
    }
}
