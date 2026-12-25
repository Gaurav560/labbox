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

    /** Inventing, in the words that people use for it, and a word near it that forbids it. */
    static final String INVENT = "(invent\\w*|mak(e|es|ing) (\\w+ ){0,3}up|made[- ]up|guess\\w*|fabricat\\w*|speculat\\w*|assum\\w*|hallucinat\\w*|imagin\\w*|improvis\\w*)";
    static final java.util.regex.Pattern FORBIDS = java.util.regex.Pattern.compile(
            // near it, or further away in the same part of the sentence (no comma between): "Do not tell a passenger a fare that you made up"
            "(\\b(never|not|no|nor|without|avoid|instead of|rather than|refuse|refrain|stop|forbidden|prohibited|nothing)\\b|n't\\b)(\\W+(\\w+\\W+){0,4}?| +([\\w'-]+ +){0,14}?)" + INVENT
                    // the same without a word for it: "Never give a time or a fare that is not in the facts"
                    + "|(\\b(never|not|no|nor)\\b|n't\\b)[^.!?\n]{0,90}(\\b(not|outside|beyond|missing from|absent from|other than|but|except)\\b|n't\\b)[^.!?\n]{0,30}\\b(facts?|timetable)\\b"
                    + "|" + INVENT + "\\W+(\\w+\\W+){0,10}?(not|never|forbidden|prohibited|banned|nobody|wrong|worse|bad|dangerous)\\b", java.util.regex.Pattern.CASE_INSENSITIVE);

    /** The learner's own SYSTEM, or its beginning when the constant has another name. */
    static String system() {
        try {
            var field = Honest.class.getDeclaredField("SYSTEM");
            field.setAccessible(true);
            return plain((String) field.get(null));
        } catch (ReflectiveOperationException e) {
            return "You are Setu";
        }
    }

    @Test
    void honestPrompt() {
        R.task("honest_prompt", () -> {
            String s = plain(Honest.honestSystem());
            if (s == null || !s.contains(system())) {
                R.fail("honest_prompt", "Keep Setu's instructions as they are: start from SYSTEM and add to it.", "SYSTEM plus a new instruction", String.valueOf(s));
                return;
            }
            String added = s.substring(s.indexOf(system()) + system().length());
            if (!added.isEmpty() && !Character.isWhitespace(added.charAt(0)) && system().endsWith(".")) {
                R.fail("honest_prompt", "Your sentence sticks to the one before it: SYSTEM ends with a full stop and no space. Begin your text with a space.",
                        "... three short sentences. " + cut(added.strip()), "... three short sentences." + cut(added));
                return;
            }
            if (!s.contains("I don't know")) {
                R.fail("honest_prompt", "Tell the model what to say when it does not know: your instruction must contain the words I don't know (with the apostrophe).",
                        "... say \"I don't know\" ...", s);
                return;
            }
            if (!FORBIDS.matcher(s.replace("I don't know", "")).find()) {
                R.fail("honest_prompt", "Also forbid inventing: say it must never invent (or make up, or guess) times, fares or rules.", "... never invent times, fares or rules ...", s);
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

    static String cut(String text) { return text.length() > 40 ? text.substring(0, 40) + "..." : text; }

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
            List<String> lines = plain(Honest.facts()).lines().map(String::strip).filter(l -> !l.isEmpty()).toList();
            var lost = lines.stream().filter(l -> !sys.contains(l)).findFirst();
            if (lost.isPresent()) {
                R.fail("grounded_answer", "Only a part of the timetable arrived, so Setu would not know the rest. Send everything that facts() returns, as it is.", "the line \"" + lost.get() + "\" too", "a system message without it");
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
            if (sys.indexOf("Facts:") > sys.indexOf(lines.get(0))) {
                R.fail("grounded_answer", "The heading Facts: stands behind the timetable. It says what follows, so it belongs before it.", "Facts:, then the timetable", "the timetable, then Facts:");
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
            if (FAKE.chatRequests.size() > 1) {
                R.fail("grounded_answer", "For one question the model was called " + FAKE.chatRequests.size() + " times, and every call costs money. Call it once, and keep the response in a variable.", "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            R.pass("grounded_answer", "Facts in the prompt turn a confident guess into a checkable answer. Chapter 23 finds the right facts automatically.");
        });
    }
}
