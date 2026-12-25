package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Honest;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import tools.jackson.databind.JsonNode;

class Ch11Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    /** A curly apostrophe, as some keyboards and web pages write it, counts as a straight one. */
    static String plain(String s) { return s == null ? null : s.replace('\u2019', '\''); }

    /** Any wording that says in which case the rule applies (the answer is not in the facts). None of these words is in SYSTEM. */
    static final java.util.regex.Pattern CASE = java.util.regex.Pattern.compile("\\b(" + String.join("|",
            "if", "when", "whenever", "unless", "otherwise", "except", "else", "only", "in case", "in doubt", "as soon as", "as long as", "(every|each) time",
            "any question", "should (the|you|your|an?)", "instead of", "rather than", "where (the|your|no) (facts?|answers?|timetable)",
            "(no|without)( an?| the| any)? (answers?|facts?|information|data|entry)",
            "not (in|among|sure|certain|given|known|listed|covered|mentioned|answered|there|available|found|part|clear|written|included|provided)",
            "(do|does|is|are|did)( not|n't) (have|know|contain|cover|say|mention|list|answer|find|include|give|show|hold|tell|appear)",
            "(cannot|can't|can not|could not|couldn't) (find|answer|see|tell|give|be)",
            "missing", "absent", "outside", "beyond", "unsure", "unknown", "uncertain", "silent", "lacks?", "lacking", "leaves? (out|open)")
            + ")\\b", java.util.regex.Pattern.CASE_INSENSITIVE);

    @Test
    void honestPrompt() {
        R.task("honest_prompt", () -> {
            String s = plain(Honest.honestSystem());
            if (s == null || !s.contains("You are Setu")) {
                R.fail("honest_prompt", "Keep Setu's instructions: start from SYSTEM and add to it.", "SYSTEM plus a new instruction", String.valueOf(s));
                return;
            }
            if (!s.contains("I don't know")) {
                R.fail("honest_prompt", "Tell the model what to say when it does not know: your instruction must contain the words I don't know (with the apostrophe).",
                        "... say \"I don't know\" ...", s);
                return;
            }
            if (!s.toLowerCase().contains("invent") && !s.toLowerCase().contains("make up") && !s.toLowerCase().contains("guess")) {
                R.fail("honest_prompt", "Also forbid inventing: say it must never invent (or make up, or guess) times, fares or rules.");
                return;
            }
            if (!CASE.matcher(s.replace("I don't know", "")).find()) {
                R.fail("honest_prompt", "The model is told what to say, but not when. So it could say I don't know to every question. Add the case: the answer is not in the facts that it was given.",
                        "If the answer is not in the facts ..., or your own words for it", s);
                return;
            }
            if (!s.toLowerCase().contains("station")) {
                R.fail("honest_prompt", "The passenger still needs an answer from somebody: when Setu does not know, it should suggest the station office. Add that to the instruction.",
                        "... suggest the station office ...", s);
                return;
            }
            R.pass("honest_prompt", "Permission to say I don't know is the cheapest defence against hallucinations.");
        });
    }

    @Test
    void groundedAnswer() {
        R.task("grounded_answer", () -> {
            FAKE.reset();
            FAKE.script = body -> FakeOpenAi.Reply.text("It reaches Karjat at 18:40.");
            ChatModel model = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build();
            String question = "When does the Monsoon Mail reach Karjat?";
            String got = Honest.ask(model, question);
            JsonNode req = FAKE.chat(-1);
            List<String> system = FakeOpenAi.texts(req, "system");
            String sys = system.isEmpty() ? "" : plain(system.get(0));
            if (!sys.contains("Ghat Express: Pune 07:15") && String.join("\n", FakeOpenAi.texts(req, "user")).contains("Ghat Express: Pune 07:15")) {
                R.fail("grounded_answer", "The timetable is in the user message, together with the passenger's question. Move it into the system message, below your instructions: nobody but you can write there.",
                        "the timetable in the system message", "the timetable in the user message");
                return;
            }
            if (!sys.contains("Ghat Express: Pune 07:15")) {
                R.fail("grounded_answer", "The model never saw the timetable. Build the system message from honestSystem(), a blank line, \"Facts:\" and facts().",
                        "a system message containing the timetable", sys.length() > 120 ? sys.substring(0, 120) + "..." : sys);
                return;
            }
            if (!sys.contains("I don't know")) {
                R.fail("grounded_answer", plain(Honest.honestSystem()).contains("I don't know")
                        ? "The timetable is there, but not your honest instructions. Begin the system message with honestSystem(), not with SYSTEM."
                        : "The system message begins with honestSystem(), and that does not say I don't know yet: finish the task before this one (honest_prompt) first.");
                return;
            }
            if (!sys.contains("Facts:")) {
                R.fail("grounded_answer", "The timetable is there, but the model is not told what it is. Put the heading Facts: before it, on its own line.");
                return;
            }
            if (!java.util.regex.Pattern.compile("\\n[ \\t]*\\r?\\n[ \\t]*Facts:[ \\t]*\\r?\\n").matcher(sys).find()) {
                int at = sys.indexOf("Facts:");
                R.fail("grounded_answer", "Everything is in the system message, but its parts run into each other. Put an empty line before Facts: and start the timetable on a new line.",
                        "...rules.\n\nFacts:\nSahyadri Rail...", "..." + sys.substring(Math.max(0, at - 12), Math.min(sys.length(), at + 24)) + "...");
                return;
            }
            if (!FakeOpenAi.texts(req, "user").equals(List.of(question))) {
                R.fail("grounded_answer", "The facts arrived. Now send the question, unchanged, as the user message.", question, String.join(" / ", FakeOpenAi.texts(req, "user")));
                return;
            }
            if (!FakeOpenAi.systemFirst(req)) {
                R.fail("grounded_answer", "Both messages arrived, but in the wrong order. The instructions and the facts come first, then the question.", "system, user", "user, system");
                return;
            }
            if (!"It reaches Karjat at 18:40.".equals(got)) {
                R.fail("grounded_answer", "Return the answer's text: aiMessage().text().", "It reaches Karjat at 18:40.", String.valueOf(got));
                return;
            }
            R.pass("grounded_answer", "Facts in the prompt turn a confident guess into a checkable answer. Chapter 23 finds the right facts automatically.");
        });
    }
}
