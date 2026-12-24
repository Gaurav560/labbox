package com.setu.check;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Bill;

import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.openai.OpenAiChatModel;

class Ch12Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void tokenUsage() {
        R.task("token_usage", () -> {
            FAKE.reset();
            ChatModel model = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            ChatResponse r = model.chat(UserMessage.from("Hi"));
            Bill.Usage u = Bill.usage(r);
            if (u == null || u.inputTokens() != 42 || u.outputTokens() != 8) {
                R.fail("token_usage", "The server reported 42 tokens in and 8 out. The counts are in the response's metadata, as a TokenUsage: one count for the input, one for the output.",
                        "Usage[inputTokens=42, outputTokens=8]", String.valueOf(u));
                return;
            }
            R.pass("token_usage", "Every answer carries its own receipt. Log it, and you always know what Setu costs.");
        });
    }

    /** The price constants in the learner's own file. */
    static double price(String name) throws Exception {
        var field = Bill.class.getDeclaredField(name);
        field.setAccessible(true);
        return field.getDouble(null);
    }

    @Test
    void answerCost() {
        R.task("answer_cost", () -> {
            double in = price("INPUT_PER_MILLION");
            double out = price("OUTPUT_PER_MILLION");
            // 0.15 and 0.60 were the prices in this file before December 2026: a workspace from then keeps them.
            if (!(in == 0.10 && out == 0.50) && !(in == 0.15 && out == 0.60)) {
                R.fail("answer_cost", "Keep the two prices at the top of Bill.java as they were given.", "0.10 in, 0.50 out", in + " in, " + out + " out");
                return;
            }
            int[][] cases = {{1_000_000, 0}, {0, 1_000_000}, {180, 60}, {0, 0}};
            for (int[] c : cases) {
                double want = (c[0] * in + c[1] * out) / 1_000_000;
                double got = Bill.dollars(new Bill.Usage(c[0], c[1]));
                if (Math.abs(got - want) > 1e-12) {
                    String hint = c[1] == 1_000_000 && Math.abs(got - in) < 1e-12
                            ? "Output tokens have their own price: OUTPUT_PER_MILLION."
                            : got == 0 ? "It came back as 0: is there a whole-number division in your formula? Keep a double in every division."
                            : "Each kind of token has its own price, and both prices are for a million tokens.";
                    R.fail("answer_cost", "dollars(" + c[0] + " in, " + c[1] + " out) is wrong. " + hint, String.format("%.6f", want), String.valueOf(got));
                    return;
                }
            }
            R.pass("answer_cost", "An output token costs five times as much as an input token. Short answers are the cheapest optimisation there is.");
        });
    }
}
