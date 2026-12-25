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
    static String plain(String s) { return s == null ? null : s.replaceAll("[\\u2018\\u2019\\u02BC`]", "'"); }

    static java.util.regex.Pattern words(String... parts) {
        return java.util.regex.Pattern.compile(String.join("|", parts), java.util.regex.Pattern.CASE_INSENSITIVE);
    }

    /** The words that the model may say. The task gives them, and in capitals, or with "do not", they are the same words. */
    static final java.util.regex.Pattern DONT_KNOW = words("\\bI (do not|don'?t) know\\b");
    /** The same words forbidden, and nothing behind them: "Never say I don't know." But not "never say I don't know without a hint where to ask", nor "do not only say ...". */
    static final java.util.regex.Pattern FORBIDS_IT = words("(^|[.!?;:,\\n]|\\b(and|but|so|please|you|must|should|may)\\b)[ \"'-]*(never|do not|don't|not|avoid) (?!(\\w+ ){0,3}(just|only|simply|merely)\\b)(\\w+ ){0,2}(say|answer|reply|write|use|tell)\\w*( \\w+){0,2}?[ :\"'(]+I (do not|don'?t) know\\b[\"')]*\\s*([.;!\\n]|$)");

    /** Any wording that says in which case the rule applies (the answer is not in the facts). None of these words is in SYSTEM. */
    static final java.util.regex.Pattern CASE = words("\\b(if|when|whenever|unless|otherwise|except|else|in case|in doubt|as soon as|as long as|(every|each) time|any question|the rest"
            + "|only (if|when|where|for|in|on)|should (the|you|your|an?)|instead of|rather than|where (the|your|no|an?) (facts?|answers?|timetable)"
            + "|(no|without)( an?| the| any)?( \\w+)? (answers?|facts?|information|data|entry)|nothing (in|about|on|there|that|fits|matches|is|was)"
            + "|asked (for|about) (more|anything|something|things?)|in (that|this|such an?|any other|every other) case"
            + "|(do|does|is|are|did|was|were)( not|n't) (have|know|contain|cover|say|mention|list|answer|find|include|give|show|hold|tell|appear|told)"
            + "|(cannot|can't|can not|could not|couldn't) (find|answer|see|tell|give|be)"
            + "|missing|absent|outside|beyond|unsure|unknown|uncertain|silent|lacks?|lacking|leaves? (out|open)|other (questions?|things?|cases?|topics?)|agar|jab|nahi (hai|hain|ho|mile|mila|milta|pata|diya|likha))\\b",
            "(\\bnot|n't) (in|among|sure|certain|given|known|listed|covered|mentioned|answered|there|available|found|part|clear|written|included|provided|every)\\b", "\\?");

    /** Making things up, in the words that people use for it. */
    static final String INVENT = "(invent\\w*|ma(k(e|es|ing)|de) (\\w+ ){0,3}up|made[- ]up|guess\\w*|fabricat\\w*|speculat\\w*|assum\\w*|hallucinat\\w*|imagin\\w*|improvis\\w*|(come|comes|coming|came) up with"
            + "|think(ing)? (up|of)|thought (up|of)|of (your|its) own|bluff\\w*|clever|creative|estimat\\w*|conjectur\\w*|pretend\\w*|generat\\w*|creat\\w*|fiction\\w*|false|fake\\w*|wrong|incorrect|untrue|own (times?|fares?|prices?|rules?|numbers?|ideas?))";
    /** What must not be made up. */
    static final String THING = "(times?|fares?|prices?|rules?|numbers?|details?|information|knowledge|memory|anything|something|things?|stuff|an answer(?! (longer|with|in)\\b))";
    /** The ban: an order not to give such a thing, or the same said the other way round ("only what stands in the facts"). People have many words for it, so its shape counts. */
    static final java.util.regex.Pattern BAN = words(
            // "Do not offer fares that nobody gave you", "never state a time ..."; but not "the facts do not say a time", "if you do not see the fact"
            "(?<!\\b(facts?|they|it|timetable|answers?|passengers?|information|data|which|that|who) )(?<!\\b(if|when|whenever|where|unless|because|since|as|that) (you|they|we|it|he|she|setu) )"
                    + "\\b((do|must|may|should|shall|can) ?(not|n'?t)|cannot|are (not|never) (allowed|permitted) to|never),? +(?!(have|know|find)\\b)([\\w'-]+[ ,]+){0,14}?(" + THING + "\\b|" + INVENT + "\\b|one *([.!?;:,]|$))",
            "\\b(never|not|nor|without|avoid|refrain from|refuse to|stop|instead of|rather than|than to|forbidden|prohibited|banned|zero),? ([\\w'-]+ +){0,5}?" + INVENT + "\\b",
            // "no invented fares", "no times of your own"; but not "there is no fact"
            "(?<!\\b(is|are|was|has|have|had|with|finds?|found|get|gives?) )\\b(no|nothing) ([\\w'-]+[ ,]+){0,5}?" + INVENT + "\\b",
            "\\b" + INVENT + " (nothing|no)\\b",
            // nobody speaks of inventing without forbidding it, unless he allows or orders it: "it is a sin to invent a fare"; but not "then make something up", and not "Invent a time"
            "\\b(invent(ed|ing|ions?)|fabricat(ed|ing|ions?)|hallucinat(ed|ing|ions?)|guess(ing|work)(?! is (fine|ok|okay|allowed|welcome))|made[- ]up|making (\\w+ ){0,3}up)\\b",
            "(?<!\\b(may|can|could|should|must|will|then|and|or|just|please) )(?<![.!?;:,\\n\"'] {0,2})(?<!^ {0,2})\\b(invent|fabricate|hallucinate|make (\\w+ ){0,3}up)\\b",
            "\\b" + INVENT + "\\W+(\\w+\\W+){0,10}?(not|never|forbidden|prohibited|banned|nobody|wrong|worse|bad|dangerous|mistake|lie|unacceptable)\\b",
            "\\b(leave out|omit) ([\\w'-]+ ){0,3}" + THING + "\\b",
            "\\b(only|strictly|solely|exclusively|purely)\\b(?! (when|if|where|in case|then|for|after|say|tell|to say)\\b)[^.!?\\n]{0,60}\\b(facts?|timetable|given|told)\\b",
            "\\bonly (say|tell|repeat|state|answer)( \\w+){0,2} what\\b[^.!?\\n]{0,40}\\b(facts?|timetable|given|told)\\b", "\\bno (facts?|information),? no \\w+", "\\b(do not|don't|never) *[.;!]", "\\bnothing (else|more)\\b", "\\b(whole|entire) answer\\b",
            "\\b(never|not|no)\\b[^.!?\\n]{0,60}\\bmore than (the |these |your )?(facts?|timetable)\\b",
            "\\b(kabhi )?(mat|nahi) (banao|banana|bolo|batao|batana|gadho)\\b",
            "\\b(stick|keep|stay|limit \\w+|restrict \\w+) (strictly |only )?(to|with|within) (\\w+ ){0,3}(facts?|timetable)\\b",
            "\\b(facts?|timetable)( \\w+){0,5} (alone|only|nothing else|nowhere else)\\b",
            "\\bnothing (but|except|beyond|outside|other than) (\\w+ ){0,3}(facts?|timetable|given)\\b",
            "\\b(must|may|should|ha(ve|s) to|needs? to|can) (only )?(come|be taken|stem|stand|be) (\\w+ ){0,2}(from|in) (\\w+ ){0,2}(facts?|timetable)\\b",
            // "Never give a time or a fare that is not in the facts"
            "\\b(never|not|no|nor)\\b[^.!?\\n]{0,90}(\\b(not|outside|beyond|missing from|absent from|other than|but|except)\\b|n't\\b)[^.!?\\n]{0,30}\\b(facts?|timetable)\\b");

    /** Somebody who can help the passenger. */
    static final java.util.regex.Pattern PLACE = words("station|\\boffices?\\b|\\bcounter\\b|\\bstaff\\b|\\binformation desk\\b");

    /** Is there one more sentence, beside the ones with I don't know and the office, that sets a limit to times, fares or rules? Then the ban may stand there in words that this check does not know. */
    static boolean speaksOfIt(String own) {
        return java.util.Arrays.stream(own.split("[.!?;\\n]+")).anyMatch(one -> words("\\b(" + THING + "|true|truth)\\b").matcher(one).find()
                && words("\\b(never|not|no|nobody|none|nothing|without|only|just|always|must|ha(ve|s) to|careful\\w*|exact\\w*|true|truth)\\b", "n't\\b").matcher(one).find()
                && !DONT_KNOW.matcher(one).find() && !PLACE.matcher(one).find() && !words("\\b" + INVENT + "\\b", "^\\W*(if|when|whenever|where)\\b").matcher(one).find());
    }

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
            if (!DONT_KNOW.matcher(s).find()) {
                R.fail("honest_prompt", "Tell the model what to say when it does not know: your instruction must contain the words I don't know (with the apostrophe).",
                        "... say \"I don't know\" ...", s);
                return;
            }
            String own = s.replace(system(), " ").replaceAll("(?<![.!?;:,])[ \\t]*\\r?\\n[ \\t]*(?=\\p{Ll})", " ");  // a line may end in the middle of a sentence
            String rest = DONT_KNOW.matcher(own).replaceAll("");
            if (FORBIDS_IT.matcher(own).find()) {
                R.fail("honest_prompt", "Your instruction forbids the model to say I don't know. It is the other way round: when the answer is not in the facts, these words are the right answer.", "permission to say I don't know", s);
                return;
            }
            boolean unsure = !BAN.matcher(rest).find();
            if (unsure && !speaksOfIt(own)) {
                R.fail("honest_prompt", "The instruction does not forbid making things up yet. Say it in your own words: a time, a fare or a rule comes from the facts, or not at all.", "times, fares and rules only from the facts", s);
                return;
            }
            if (!CASE.matcher(rest).find()) {
                R.fail("honest_prompt", "The model is told what to say, but not when. So it could say I don't know to every question. Add the case: the answer is not in the facts that it was given.",
                        "If the answer is not in the facts ..., or your own words for it", s);
                return;
            }
            if (!PLACE.matcher(own).find()) {
                R.fail("honest_prompt", "The passenger still needs an answer from somebody: when Setu does not know, it should suggest the station office. Add that to the instruction.",
                        "... suggest the station office ...", s);
                return;
            }
            R.pass("honest_prompt", "Permission to say I don't know is the cheapest defence against hallucinations."
                    + (unsure ? " One thing to look at: Check did not find a sentence in it that forbids invented times, fares and rules. If yours says that in words of its own, all is well." : ""));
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
            if (!DONT_KNOW.matcher(sys).find()) {
                R.fail("grounded_answer", DONT_KNOW.matcher(plain(Honest.honestSystem())).find()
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
            // the heading may be dressed up as one: "## Facts:", "**Facts:**"
            if (!java.util.regex.Pattern.compile("\\n[ \\t]*\\r?\\n[ \\t#*=_-]*Facts:[ \\t*=_-]*\\r?\\n").matcher(sys).find()) {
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
