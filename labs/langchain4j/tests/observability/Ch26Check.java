package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Assistant;
import com.setu.Eval;
import com.setu.Models;
import com.setu.UsageLog;

import dev.langchain4j.service.AiServices;

class Ch26Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void usageListener() {
        R.task("usage_listener", () -> {
            UsageLog log = new UsageLog();
            Assistant setu = AiServices.create(Assistant.class, Models.chatModel(FAKE.baseUrl(), "k", log));
            FAKE.reset();
            setu.chat("Hello");
            setu.chat("When does the Ghat Express leave?");
            // The fake model reports 42 tokens in and 8 out for every call.
            String got = log.calls() + " calls, " + log.inputTokens() + " in, " + log.outputTokens() + " out";
            if (log.calls() != 2) {
                R.fail("usage_listener", "Two answers came back, so onResponse ran twice: add 1 to calls each time.", "2 calls, 84 in, 16 out", got);
                return;
            }
            if (log.inputTokens() != 84 || log.outputTokens() != 16) {
                R.fail("usage_listener", log.inputTokens() == 16 && log.outputTokens() == 84 ? "The two totals are swapped: input tokens belong in inputTokens, output tokens in outputTokens."
                        : "The calls are counted, but the tokens are not right. Each answer's metadata has its token usage: add the input count to one total and the output count to the other, for every answer.",
                        "2 calls, 84 in, 16 out", got);
                return;
            }
            // A server that sends no token counts: the call still counts, the totals stay, and nothing may break.
            var silent = dev.langchain4j.model.chat.response.ChatResponse.builder().aiMessage(dev.langchain4j.data.message.AiMessage.from("Hello")).build();
            var request = dev.langchain4j.model.chat.request.ChatRequest.builder().messages(dev.langchain4j.data.message.UserMessage.from("Hello")).build();
            String broke = "";
            try {
                log.onResponse(new dev.langchain4j.model.chat.listener.ChatModelResponseContext(silent, request, dev.langchain4j.model.ModelProvider.OPEN_AI, new java.util.HashMap<>()));
            } catch (RuntimeException e) {
                broke = R.shortError(e);
            }
            if (!broke.isEmpty() || log.calls() != 3 || log.inputTokens() != 84 || log.outputTokens() != 16) {
                R.fail("usage_listener", "Your counting is right while the server sends token counts. Some servers send none, and then tokenUsage() is null: count that call too, and leave the two totals as they are.",
                        "3 calls, 84 in, 16 out", broke.isEmpty() ? log.calls() + " calls, " + log.inputTokens() + " in, " + log.outputTokens() + " out" : broke);
                return;
            }
            R.pass("usage_listener", "Every call counted, without touching Setu's code: a listener sees the model's traffic from the side.");
        });
    }

    @Test
    void goldenEval() {
        R.task("golden_eval", () -> {
            List<Eval.Golden> golden = List.of(new Eval.Golden("When does the Ghat Express leave?", "07:15"), new Eval.Golden("Do small children pay?", "Free"),
                    new Eval.Golden("What is the fare to Karjat?", "140"), new Eval.Golden("Is there wifi?", "don't know"));
            int[] asked = {0};
            Assistant fake = q -> {
                asked[0]++;
                return switch (q) {
                    case "When does the Ghat Express leave?" -> "It leaves at 07:15.\nHave a good journey!";   // a real answer can have two lines
                    case "Do small children pay?" -> "Children under 5 travel FREE.";
                    case "What is the fare to Karjat?" -> "The fare is Rs 400.";
                    default -> "I don't know, please ask the station office.";
                };
            };
            // What passRate prints is caught, so the MISSED line can be read.
            var printed = new java.io.ByteArrayOutputStream();
            java.io.PrintStream screen = System.out, errors = System.err;
            double got;
            System.setOut(new java.io.PrintStream(printed, true, java.nio.charset.StandardCharsets.UTF_8));
            System.setErr(System.out);   // a line on the error stream is printed too
            try {
                got = Eval.passRate(fake, golden);
            } finally {
                System.setOut(screen);
                System.setErr(errors);
            }
            List<String> missed = printed.toString(java.nio.charset.StandardCharsets.UTF_8).lines().map(String::strip).filter(l -> l.startsWith("MISSED")).toList();
            if (Math.abs(got - 0.75) > 1e-9) {
                String hint = asked[0] == 0 ? "No question has reached the assistant yet. Send every question of golden to it, with assistant.chat(...)."
                        : asked[0] != golden.size() ? "Your code asked " + asked[0] + (asked[0] == 1 ? " question" : " questions") + ", but the list that it was given holds four here. Go through the whole parameter golden, ask each question once, and return only after the last one."
                        : got == 0 && missed.size() == golden.size() ? "Your code reported all four as MISSED, also \"It leaves at 07:15. Have a good journey!\" for 07:15. An answer is a whole sentence, so it never equals the short text. Look whether it contains that text."
                        : got == 0 ? "The share came back as 0. If you count the answers and then divide two whole numbers, Java drops everything after the point: make one of them a double first."
                        : Math.abs(got - 0.5) < 1e-9 && missed.stream().anyMatch(l -> l.contains("Ghat Express"))
                        ? "The answer about the Ghat Express contains 07:15, but it has two lines, and your test missed it. matches(...) looks at one line and reads the text as a pattern: contains(...) looks at the whole text."
                        : Math.abs(got - 0.5) < 1e-9
                        ? "\"Children under 5 travel FREE.\" should pass for \"Free\": lower-case both texts before contains(...)."
                        : "Ask every question, count the answers that contain mustContain (ignoring capitals), and return passed / size as a double.";
                R.fail("golden_eval", "Three of these four answers are right. " + hint, "0.75", String.valueOf(got));
                return;
            }
            if (asked[0] != golden.size()) {
                R.fail("golden_eval", "The share is right, but the four questions were asked " + asked[0] + " times. Ask each question once and keep the answer in a variable: every call costs money, and a second answer can be another one.",
                        "4 calls", asked[0] + " calls");
                return;
            }
            if (missed.size() != 1 || !missed.get(0).contains("What is the fare to Karjat?") || !missed.get(0).toLowerCase().contains("the fare is rs 400.")) {
                R.fail("golden_eval", "The share is right. One of the four answers is wrong, so also print one line for it that starts with MISSED: and shows the question and the answer. A score alone does not say what to repair.",
                        "MISSED: What is the fare to Karjat? -> The fare is Rs 400.", missed.isEmpty() ? "no line that starts with MISSED" : String.join(" / ", missed));
                return;
            }
            R.pass("golden_eval", "A number for quality: change the prompt or the model, run the golden set, and see if it went up or down.");
        });
    }
}
