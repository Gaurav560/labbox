package com.atlas.check;

import java.util.List;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** Chapter 2: the system prompt, and a prompt template. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch02Check {
    static Pattern any(String... forms) {
        return Pattern.compile(String.join("|", forms), Pattern.CASE_INSENSITIVE);
    }

    // The rules are the learner's own sentences, and people have many words for one idea. What a guide has to be told besides who it is:
    /** 1. How to answer: how long, in which words ... */
    static final Pattern LENGTH = any("\\b(short\\w*|brief\\w*|brevity|little|concise\\w*|crisp\\w*|compact|length|quick\\w*|to the point|small answers?|long (answers?|texts?|essays?)|detailed)\\b",
            "\\b(\\d+|one|two|three|four|five|six|few|couple of)( ?(-|to|or) ?(\\d+|two|three|four|five))? (\\w+ ){0,2}(sentences?|words?|lines?|paragraphs?|characters)\\b",
            "\\b(answer|reply|text)\\w* (\\w+ ){0,3}(fits?|small|tiny)\\b", "\\bnormal words\\b",
            "\\b(simpl\\w+|plain\\w*|easy|easily|clear\\w*|layman\\w*|jargon|everyday|(difficult|hard|big) words|understands?|can follow|language|english|hindi|marathi)\\b");
    /** ... or in which tone. The tone of "the friendly guide" and of "decline kindly" says nothing about the answers. */
    static final Pattern TONE = any("\\b(tone|style|voice|friendly|friend|warm\\w*|kind\\w*|polite\\w*|cheerful\\w*|patien\\w+|nice\\w*|encouraging|human|formal|informal|fun|funny|humou?r\\w*|smile|light|child\\w*|kids?|school class|teacher|year.?olds?|famil\\w+)\\b");
    static final Pattern OTHER_TONE = any("\\b(friendly|kind|polite|helpful|nice|cheerful|warm|patient) (?=(\\w+ ){0,2}(guide|robot|assistant|host|voice|helper)\\b)",
            "(?<!\\b(answer|reply|speak|talk|respond|explain|help|greet|greet people|answer visitors) )\\b(kindly|politely|nicely|gently|courteously|with a smile|in an? (nice|friendly|kind|polite) way)\\b", "\\b(kind|friendly|polite|nice) (no|refusal)\\b");

    static final String TOPIC = "(museum\\w*|scien\\w*|exhibits?)";
    /** 2. What to do with every other request: only these topics, a no to the rest, or the rest by one of its names. */
    static final Pattern OTHERWISE = any("\\b(only|just|solely|exclusively|purely|nothing (but|other than)|restrict\\w*|limit\\w*|stick|stay|remain|keep|confine\\w*|focus\\w*|sirf)\\b[^.!?\\n]{0,60}\\b" + TOPIC + "\\b",
            "\\b" + TOPIC + "\\b[^.!?\\n]{0,40}\\b(only|exclusively|alone|no others?)\\b", "\\bnothing else\\b",
            "\\b(declin\\w*|refus\\w*|reject\\w*|ignor\\w*|turn\\w* (\\w+ ){0,3}(down|away|back)|apologi[sz]\\w*|sorry|steer|redirect|(bring|lead|take) (\\w+ ){0,3}back|mana kar\\w*)\\b",
            "\\b(say|says|a|an|get|gets|give|is) (\\w+ )?no\\b(?! (answer|information|idea|facts?|jargon|invent|made|wrong|false))",
            "\\b(can't|cannot|can not|don't|do not|won't|will not|not able to) (help|do|answer|talk|go|discuss)\\b[^.!?\\n]{0,40}\\b(that|it|with|other|others|anything|into|here)\\b",
            "\\b(not|never) (to )?(answer|help with|discuss|talk about|reply to)\\b[^.!?\\n]{0,30}\\b(questions?|requests?|topics?|anything)\\b", "\\banything (that|which)\\b[^.!?\\n]{0,40}(\\bnot\\b|n't\\b)",
            "\\bnot (your|my|our|a|the) (\\w+ )?(job|task|topic|business|field|assistant)\\b", "\\bnot for you\\b", "\\bnot about\\b",
            "\\b(any|every)(thing|one|body)? else\\b", "\\ball else\\b", "\\bsomething (else|different)\\b", "\\bother (stuff|things?|topics?|subjects?|questions?|quer(y|ies)|requests?|matters?|wishes|prompts?)\\b",
            "\\b(?<!like )others\\b", "\\b(unrelated|off.?topic|irrelevant|out of scope|outside|beyond|nothing to do with|not related|rest(?! (of|assured|a|for a)\\b)|baaki)\\b", "\\bdifferent (topic|question|request|subject|thing)s?\\b", "\\bother than\\b", "\\bleave (the|this|that|your) (topic|subject|museum)",
            "(\\b(never|not|no|nobody|none|nor)|n't)\\b[^.!?\\n]{0,50}\\b(poems?|homework|code|letters?|politics|sports?|cricket|recipes?|holidays?|jokes?|essays?|songs?|films?)\\b",
            "\\b(poems?|homework|recipes?|cricket|films?)\\b[^.!?\\n]{0,80}(\\b(not|no|nothing|never|only)|n't)\\b");
    static final Pattern EVERYTHING = any("\\bwhatever\\b", "\\b(about|with) (anything|everything)\\b", "\\b(every|any|all) (question|request|topic)s?\\b(?! (about|on|related|that))");

    /** 3. What never to make up, or what to say when it does not know. */
    static final Pattern LIMIT = any("\\b(invent\\w*|ma(k(e|es|ing)|de)[ -](\\w+ ){0,4}up|mislead\\w*|confess\\w*|no clue|fairy tales?|guess\\w*|fabricat\\w*|speculat\\w*|assum\\w*|hallucinat\\w*|imagin(?!e (that )?you)\\w*|improvis\\w*|bluff\\w*|pretend\\w*|cook (\\w+ ){0,3}up|com(e|ing) up with|rumou?rs?)\\b",
            "\\b(do|does|did|are|is|were|was|have|has)( not|n't) (know|sure|certain|have|told|given|find)", "(\\bnot|n't) (know|known|sure|certain|given|told|available)\\b", "\\bnobody (has )?(told|gave|given)\\b",
            "\\b(unsure|uncertain|unknown|no (answer|information|idea|facts?|data)|missing|can't know|pata nahi)\\b", "\\black", "\\b(only|real|given|confirmed) (\\w+ ){0,3}facts?\\b", "\\bfacts? (\\w+ ){0,4}(given|told|sure|confirmed)\\b", "\\b(admit\\w*|gaps?)\\b", "\\b(true|truth\\w*|honest\\w*|accura\\w*|wrong|false|incorrect|galat)\\b",
            "(\\b(never|not|no)|n't)\\b[^.!?\\n]{0,60}\\b(prices?|hours|timings?|tickets?|rates?|facts|information|details?|claims?)\\b", "\\b(ask|send|tell|refer|direct|pass|go)\\w*\\b[^.!?\\n]{0,60}\\b(counter|desk|staff|reception)\\b");
    /** The opposite of it: an order to guess. */
    static final Pattern GUESS = any("(^|[.!?;:,\\n]|\\b(then|and|or|just|please|may|can|could|should|must))\\s*(invent|guess|make (?!(\\w+ ){0,2}(nothing|no) )(\\w+ ){0,3}up|improvise|estimate)\\b", "\\bmake (a|your) (\\w+ )?guess\\b", "\\bjust (say|give|tell|name) (a|some|any) (number|price|time|figure)\\b",
            "\\b(always|confiden\\w*|answer)\\b[^.!?\\n]{0,60}\\beven (if|when) you (are not|aren't|do not|don't|are un)");
    static final Pattern NOT = any("\\b(never|not|no|nor|without|avoid|nothing|instead of|rather than|cannot|dont)\\b", "n't\\b");

    static List<String> sentences(String s) {
        return java.util.Arrays.stream(s.split("[.!?;\\n]+")).map(String::strip).filter(x -> !x.isEmpty()).toList();
    }

    /** The parts that this English prompt does not have. */
    static List<String> missing(String s) {
        List<String> out = new java.util.ArrayList<>();
        if (!LENGTH.matcher(s).find() && !TONE.matcher(OTHER_TONE.matcher(s).replaceAll(" ")).find()) out.add("how to answer (how long, in which words)");
        if (!OTHERWISE.matcher(s).find()) out.add("what to do with every other request");
        if (!LIMIT.matcher(s).find()) out.add("what never to make up, and what to say when it does not know");
        return out;
    }

    /** The sentence with an order to guess; or null. */
    static String ordersToGuess(String s) {
        for (String one : sentences(s)) {
            var m = GUESS.matcher(one);
            // the "not" of "If you do not know a price, guess it" belongs to the case, not to the order
            if (m.find() && !NOT.matcher(one.substring(0, m.start()).replaceAll("\\b(if|when|whenever|in case|where|unless|should)\\b[^,:]*", " ")).find()) return one;
        }
        return null;
    }

    /** What makes a sentence a rule, and not a fact about the museum. */
    static final Pattern RULE = any("\\b(never|not|no|without|avoid|cannot|dont|must|should|shall|have to|always|please)\\b", "n't\\b", "^\\W*(if|when|whenever|for|in case)\\b", "\\byou (say|tell|explain|answer|give|keep|send|talk|speak|reply|leave|smile)\\b",
            "^\\W*(say|tell|answer|reply|talk|speak|be|keep|use|give|help|explain|send|point|remind|leave|stay|let|show|ask|treat|respond|write|state|mention|stop|end|take|put|do)\\b");

    /** A sentence that only says who and where: "You are Atlas ...", "Name: Atlas", "Employer: Deccan Science Museum". But "Atlas confesses when it has no clue" is a rule. */
    static final Pattern WHO = any("deccan science museum", "\\b(are|you're|you'll be|am|be|name|role|as|imagine|system)\\b[^.!?\\n]{0,25}\\batlas\\b", "^\\W*atlas\\W*$");

    /**
     * May the parts that this check does not find be there in words of their own? People say one thing in a hundred ways, so a prompt with enough to say passes, and the message names what was not found.
     * Too short for all parts, or an order to answer everything: no.
     */
    static boolean inOtherWords(String s, List<String> missing) {
        if (missing.isEmpty() || missing.toString().contains("other request") && EVERYTHING.matcher(s).find()) return false;
        int length = s.strip().split("\\s+").length;
        // sentences that this check cannot place, and among them those that sound like a rule
        var unread = sentences(s).stream().filter(x -> x.split("\\s+").length > 2 && !WHO.matcher(x).find() && !LENGTH.matcher(x).find()
                && !TONE.matcher(OTHER_TONE.matcher(x).replaceAll(" ")).find() && !OTHERWISE.matcher(x).find() && !LIMIT.matcher(x).find()).toList();
        long rules = unread.stream().filter(x -> RULE.matcher(x).find()).count();
        return missing.size() < 3 && rules >= missing.size() || switch (missing.size()) {
            case 1 -> length >= 30 && !unread.isEmpty();
            case 2 -> length >= 33 && unread.size() >= 2 && rules >= 1;
            default -> length >= 50 && rules >= 2;
        };
    }

    /** Is this prompt written in English? In another language the check only looks at its length. */
    static boolean english(String s) {
        return List.of("the", "you", "are", "is", "of", "and", "in", "to", "a", "at").stream().filter(w -> any("\\b" + w + "\\b").matcher(s).find()).count() >= 3 || s.startsWith("#");
    }

    static final FakeOpenAi AI = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @Autowired
    MockMvc mvc;

    String call(String url) throws Exception {
        return mvc.perform(get(url)).andReturn().getResponse().getContentAsString();
    }

    @Test
    void systemPrompt() {
        R.task("system_prompt", () -> {
            AI.reset();
            call("/ask?q=Is the museum open today?");
            var systems = FakeOpenAi.texts(AI.chat(-1), "system");
            if (systems.isEmpty()) {
                R.fail("system_prompt", "requests have no system message yet. Give the ChatClient a default one with builder.defaultSystem(...) before build().");
                return;
            }
            // a line may end in the middle of a sentence
            String s = String.join("\n", systems).replaceAll("[\u2018\u2019\u02BC`]", "'").replaceAll("(?<![.!?;:,\\n])[ \\t]*\\r?\\n[ \\t]*(?=\\p{Ll})", " ").toLowerCase(), flat = s.replaceAll("\\s+", " ");
            if (!flat.contains("atlas") || !flat.contains("deccan science museum")) {
                R.fail("system_prompt", "the system prompt should say who the model is (Atlas) and where (the Deccan Science Museum).", "Atlas ... Deccan Science Museum ...", String.join(" ", systems));
                return;
            }
            if (flat.contains("is the museum open today")) {
                R.fail("system_prompt", "the visitor's question ended up inside the system prompt. Keep it in the user message: the system prompt is your rules, the user message is theirs.");
                return;
            }
            String guess = english(s) ? ordersToGuess(s) : null;
            if (guess != null) {
                R.fail("system_prompt", "one of your rules lets Atlas guess: \"" + guess + "\". A guide that invents prices is worse than no guide. Tell it the opposite: what it does not know, it says.", "never invent facts; if you do not know, say so", String.join(" ", systems));
                return;
            }
            List<String> missing = english(s) ? missing(s) : s.strip().split("\\s+").length >= 20 ? List.of() : List.of("the rules");
            boolean inOtherWords = english(s) && inOtherWords(s, missing);
            if (!missing.isEmpty() && !inOtherWords) {
                R.fail("system_prompt", "the system prompt says who Atlas is and where it works. It does not say yet: " + String.join("; ", missing) + ". The table of the lesson has an example for each part.", "identity, style, what is allowed, what to do otherwise, hard limits", String.join(" ", systems));
                return;
            }
            R.pass("system_prompt", "Every conversation now starts with Atlas's own rules, in a system message the visitor cannot see." + (inOtherWords
                    ? " One thing to look at: Check did not find in it " + String.join("; nor ", missing) + ". If your prompt says that in words of its own, all is well." : ""));
        });
    }

    @Test
    void promptTemplate() {
        R.task("prompt_template", () -> {
            AI.reset();
            call("/ask?q=Hello");
            String rules = AI.chatRequests.isEmpty() ? "" : String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
            for (String[] visitor : new String[][]{{"Solar tree", "41"}, {"Camera obscura", "6"}}) {
                String exhibit = visitor[0], age = visitor[1], says = "Here is how the " + exhibit + " works.";
                AI.reset();
                AI.script = b -> FakeOpenAi.Reply.text(says);
                String body = mvc.perform(get("/explain").param("exhibit", exhibit).param("age", age)).andReturn().getResponse().getContentAsString();
                if (AI.chatRequests.isEmpty()) {
                    R.fail("prompt_template", "GET /explain never called the model.", "a call with the exhibit and the age", body);
                    return;
                }
                var users = FakeOpenAi.texts(AI.chat(-1), "user");
                String u = users.isEmpty() ? "" : users.get(users.size() - 1);
                if (u.contains("{") || u.contains("}")) {
                    R.fail("prompt_template", "a placeholder was sent to the model unfilled. Every {name} in the template needs a .param(\"name\", value).", "the exhibit and the age filled in", u);
                    return;
                }
                if (!u.contains(exhibit) || !Pattern.compile("(?<!\\d)" + age + "(?!\\d)").matcher(u).find()) {
                    R.fail("prompt_template", "for the exhibit " + exhibit + " and the age " + age + ", the user message should name both. They come from the two parameters of the method.", "... " + exhibit + " ... " + age + " ...", u.isEmpty() ? "no user message" : u);
                    return;
                }
                // "a visitor who is Solar tree years old", "the exhibit 41": no right sentence reads like this. But "Exhibit: Solar tree, years: 41" is right: there the other value has its own word.
                String old = "[ -]{0,2}(years?|yrs?|yo)\\b", before = "(age|aged|ages|old|years?|i am|i'm)(( of| is)? |\\W{1,3})";
                boolean exhibitAsAge = any(exhibit + old, "\\b" + before + exhibit).matcher(u).find(), ageAsAge = any("(?<!\\d)" + age + old, "\\b(" + before + "|(visitor|reader|audience|person|somebody|someone)\\W{1,3})" + age + "\\b").matcher(u).find();
                boolean ageAsExhibit = any("\\bexhibit\\W{1,3}" + age + "\\b(?!" + old + ")").matcher(u).find(), exhibitAsExhibit = any("\\bexhibit\\W{1,3}" + exhibit).matcher(u).find();
                if (exhibitAsAge && !ageAsAge || ageAsExhibit && !exhibitAsExhibit) {
                    R.fail("prompt_template", "the two values look exchanged: the age stands where the exhibit belongs. Compare each .param(name, value) with its placeholder.", "... " + exhibit + " ... " + age + " years old", u);
                    return;
                }
                if (AI.chatRequests.size() > 1) {
                    R.fail("prompt_template", "the model was asked " + AI.chatRequests.size() + " times for one explanation, and every call costs money. One template holds everything: send it once.", "1 call", AI.chatRequests.size() + " calls");
                    return;
                }
                String system = String.join(" ", FakeOpenAi.texts(AI.chat(-1), "system"));
                if (!system.equals(rules)) {
                    R.fail("prompt_template", system.isEmpty() ? "the explanation was asked without Atlas's system prompt. Use the ChatClient in the field chat: its default comes along with every request."
                            : "this request has a system message of its own, and it took the place of Atlas's rules. Leave .system(...) out: the default comes along by itself.", rules.isEmpty() ? "no system message" : rules.lines().findFirst().orElse("") + " ...", system);
                    return;
                }
                if (!says.equals(body)) {
                    R.fail("prompt_template", "the model gave an explanation, but /explain gave back something else. Return the text of its answer.", says, body);
                    return;
                }
            }
            R.pass("prompt_template", rules.isEmpty() ? "The template filled in the exhibit and the age. As soon as the system prompt stands on the builder, it comes along by itself."
                    : "The template filled in the exhibit and the age; the system prompt came along by itself.");
        });
    }
}
