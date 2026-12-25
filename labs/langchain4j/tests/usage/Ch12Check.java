package com.setu.check;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.ToDoubleBiFunction;
import java.util.stream.IntStream;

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
                String why = u != null && u.inputTokens() == 8 && u.outputTokens() == 42 ? "Your two counts are swapped: a Usage takes the input tokens first."
                        : u != null && (u.inputTokens() == 50 || u.outputTokens() == 50) ? "50 is the total of the call, input and output together. Take the count of each side: TokenUsage has one method for the input and one for the output."
                        : "The counts are in the response's metadata, as a TokenUsage: one count for the input, one for the output.";
                R.fail("token_usage", "The server reported 42 tokens in and 8 out. " + why, "Usage[inputTokens=42, outputTokens=8]", String.valueOf(u));
                return;
            }
            // A second answer with other counts: the numbers must come from the response, not from this page.
            FAKE.tokensIn = 36;
            FAKE.tokensOut = 17;
            Bill.Usage v = Bill.usage(model.chat(UserMessage.from("Hello! Which trains do you run?")));
            if (v == null || v.inputTokens() != 36 || v.outputTokens() != 17) {
                R.fail("token_usage", "The first answer was right, but for a second one, which read 36 tokens and wrote 17, usage(...) returned something else. Take both counts from the `response` that the method receives.",
                        "Usage[inputTokens=36, outputTokens=17]", String.valueOf(v));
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

    /** 0.000048, not 4.8E-5. */
    static String plain(double d) {
        return new java.math.BigDecimal(d).round(new java.math.MathContext(6)).stripTrailingZeros().toPlainString();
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
            int m = 1_000_000;
            // What the usual slips would answer for i tokens in and o out, and what to say to each.
            Map<ToDoubleBiFunction<Integer, Integer>, String> slips = new LinkedHashMap<>();
            slips.put((i, o) -> 0, "It is always 0.");
            slips.put((i, o) -> i / m * in + o / m * out, "Your formula divides two whole numbers, and Java throws the fraction away: 180 / 1_000_000 is 0. Multiply by the price first: it is a double.");
            slips.put((i, o) -> (i * out + o * in) / m, "Your two prices are swapped: INPUT_PER_MILLION is for the tokens that go in.");
            slips.put((i, o) -> i * in / m, "Only the input is on your bill. Add the part for the output tokens.");
            slips.put((i, o) -> o * out / m, "Only the output is on your bill. Add the part for the input tokens.");
            slips.put((i, o) -> (i + o) * in / m, "Output tokens have their own price: OUTPUT_PER_MILLION.");
            slips.put((i, o) -> (i + o) * out / m, "Input tokens have their own price: INPUT_PER_MILLION.");
            slips.put((i, o) -> (i + o) * (in + out) / m, "Each token is on your bill at both prices. Input tokens cost the one price, output tokens the other.");
            slips.put((i, o) -> i * in / m * (o * out / m), "Add the two parts; you multiply them.");
            slips.put((i, o) -> i * in + o * out, "The prices are for a million tokens. Divide by 1_000_000.");
            slips.put((i, o) -> (i * in + o * out) / 1000, "The prices are for a million tokens, not for a thousand.");
            slips.put((i, o) -> i * in + o * out / m, "Only the second part of your sum is divided by a million. Divide both parts, or put the sum in brackets.");
            slips.put((i, o) -> (i * in + o * out) / m * 100, "That is the price in cents. Return dollars.");
            slips.put((i, o) -> Math.round((i * in + o * out) / m * 100) / 100.0, "Your result is rounded to whole cents, and one answer costs far less than a cent. Do not round.");
            slips.put((i, o) -> Math.round(i * in + o * out) / 1e6, "Your result is rounded. Do not round: the bill adds up many small amounts.");
            slips.put((i, o) -> ((int) (i * in) + (int) (o * out)) / 1e6, "Somewhere in your method an int holds a part of the sum, and everything after the point is lost. Use double.");
            int[][] cases = {{180, 60}, {m, 0}, {0, m}, {7, 3}, {600_000, 900_000}, {1234, 5678}, {0, 0}};
            double[] got = new double[cases.length];
            for (int i = 0; i < cases.length; i++) got[i] = Bill.dollars(new Bill.Usage(cases[i][0], cases[i][1]));
            for (int i = 0; i < cases.length; i++) {
                double want = (cases[i][0] * in + cases[i][1] * out) / m;
                if (Math.abs(got[i] - want) <= 1e-12) continue;
                String hint = "Each kind of token has its own price, and both prices are for a million tokens.";
                for (var slip : slips.entrySet()) {
                    if (IntStream.range(0, cases.length).allMatch(k -> Math.abs(got[k] - slip.getKey().applyAsDouble(cases[k][0], cases[k][1])) <= 1e-12)) {
                        hint = slip.getValue();
                        break;
                    }
                }
                R.fail("answer_cost", "dollars(" + cases[i][0] + " in, " + cases[i][1] + " out) is wrong. " + hint, plain(want), plain(got[i]));
                return;
            }
            R.pass("answer_cost", "An output token costs five times as much as an input token. Short answers are the cheapest optimisation there is.");
        });
    }
}
