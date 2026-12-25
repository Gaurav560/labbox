package com.setu.check;

import java.lang.reflect.Method;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Assistant;
import com.setu.Desk;
import com.setu.RailTools;

import dev.langchain4j.agent.tool.Tool;
import dev.langchain4j.model.openai.OpenAiChatModel;
import tools.jackson.databind.JsonNode;

class Ch19Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    // The two descriptions are the learner's own sentences. So the check looks for the idea, in whatever words: a date comes back, the next one with this name,
    // and what goes in is something that the method can read. (Words in an Indian script are nothing that a check can judge: they count as right.)
    static Pattern any(String... words) { return Pattern.compile(String.join("|", words) + "|[\\u0900-\\u0DFF]{2}", Pattern.CASE_INSENSITIVE); }

    static final Pattern DATE = any("date", "yyyy", "calendar", "\\d{4}-\\d\\d-\\d\\d", "\\bwhen (is|will)\\b", "\\bta+r[ie]+kh");
    static final Pattern NEXT = any("\\b(next|coming|upcoming|nearest|following|future|after today|agl[aei])\\b");
    static final Pattern WEEKDAY = any("(?<!\\bto)(?<!\\byester)day\\b", "week ?days", "\\bdin\\b");
    static final Pattern OTHER_SUBJECT = any("\\b(fares?|tickets?|prices?|rupees|hours|timetable|trains?|platform|seats?|weather)\\b");
    static final Pattern ENGLISH = any("english", "\\bfull (\\w+ )?name", "(mon|tues|wednes|thurs|fri|satur|sun)day"), NOT = any("\\b(not|no|never|without|cannot|dont)\\b", "n[\u2019']t\\b");

    /** What a description may say wrongly: words for it, the words that make it right again, and (for what goes in) an example that the method would have to read. */
    record Slip(String what, Pattern words, Pattern unless, String example) {
        boolean in(String text) { return words.matcher(text).find() && !unless.matcher(text).find() && !NOT.matcher(text).find(); }
    }

    static final List<Slip> PROMISES = List.of(
            new Slip("a day in the past", any("\\b(previous|past|preceding|last) (\\w+ ){0,3}(\\w*day|one|date)\\b"), NEXT, null),
            new Slip("a day in the past", any("\\bbefore today\\b", "\\byesterday\\b"), any("\\b(after|future)\\b"), null),
            new Slip("the date of today or of tomorrow", any("\\b(today|tomorrow|current|present)(['\u2019]?s)?( calendar| system)? date\\b", "\\bdate (of |for )?(today|tomorrow)\\b"), WEEKDAY, null),
            new Slip("a number of days", any("\\b(how many|number of|count of) (\\w+ ){0,2}days\\b", "\\bdays (until|till|left|to go|remaining)\\b"), DATE, null),
            new Slip("the weekday of a given date", any("(?<!\\binstead )\\b(of|for|from) (an?|any|some|the|this|that)? ?(given |certain |particular |specific )?date\\b(?! (of|on|when|for|that|which|the|with))", "\\ba date falls\\b"), NEXT, null));
    static final List<Slip> ASKS = List.of(
            new Slip("a number", any("\\bday of the month\\b", "\\bnumbers?\\b", "\\b(numeric|digit|index)\\b", "\\b[01] ?(-|to|=|for|is) "), any("english"), "6"),
            new Slip("a short form", any("\\b(mon|tues?|wed|thu(rs?)?|fri|sat|sun)\\b"), ENGLISH, "SAT"),
            new Slip("a date", any("\\d{4}-\\d\\d-\\d\\d", "yyyy"), ENGLISH, "2026-11-28"),
            new Slip("a name in another language", any("\\b(hindi|marathi|gujarati|tamil|telugu|kannada|bengali|german|french)\\b"), ENGLISH, "SHANIVAR"));

    static boolean reads(RailTools tools, String text) {
        try {
            return String.valueOf(tools.nextDate(text)).matches("\\d{4}-\\d\\d-\\d\\d");
        } catch (RuntimeException e) {
            return false;
        }
    }

    @Test
    void dateTool() {
        R.task("date_tool", () -> {
            RailTools tools = new RailTools(Clock.fixed(Instant.parse("2026-11-23T08:00:00Z"), ZoneOffset.UTC));
            String got;
            try {
                got = tools.nextDate("saturday");
            } catch (IllegalArgumentException e) {
                R.fail("date_tool", "nextDate(\"saturday\") failed: the names of a DayOfWeek are in capital letters, and a model may write the day in any way. Upper-case the text (and trim it) first.",
                        "2026-11-28", R.shortError(e));
                return;
            }
            if (!"2026-11-28".equals(got)) {
                String real = java.time.LocalDate.now().with(java.time.temporal.TemporalAdjusters.next(java.time.DayOfWeek.SATURDAY)).toString();
                R.fail("date_tool", "On Monday 2026-11-23, nextDate(\"saturday\") should be the coming Saturday. " + (real.equals(got)
                        ? "Your answer is the Saturday after the computer's own date. Take today from the clock of the class: LocalDate.now(clock)."
                        : "Turn the text into a DayOfWeek, then move from today's date (take it from the clock field) to the next such day."),
                        "2026-11-28", String.valueOf(got));
                return;
            }
            String monday;
            try {
                monday = tools.nextDate(" Monday ");
            } catch (IllegalArgumentException e) {
                R.fail("date_tool", "nextDate(\" Monday \") failed because of the spaces around the day: trim the text first.", "2026-11-30", R.shortError(e));
                return;
            }
            if (!"2026-11-30".equals(monday)) {
                R.fail("date_tool", "On a Monday, nextDate(\"Monday\") is the Monday after, a week later: TemporalAdjusters.next, not nextOrSame.", "2026-11-30", String.valueOf(monday));
                return;
            }
            // Another day and another year: the answer must be calculated, not taken from the lesson's table.
            RailTools later = new RailTools(Clock.fixed(Instant.parse("2026-12-30T08:00:00Z"), ZoneOffset.UTC));
            String friday = later.nextDate("friday");
            if (!"2027-01-01".equals(friday)) {
                R.fail("date_tool", "The dates of the lesson's table are right. But on Wednesday 2026-12-30, nextDate(\"friday\") should be the first day of the new year. Calculate every answer from the clock and the day that the method receives.", "2027-01-01", String.valueOf(friday));
                return;
            }
            Method m = RailTools.class.getMethod("nextDate", String.class);
            if (m.getAnnotation(Tool.class) == null) {
                R.fail("date_tool", "The method works, but the model cannot see it: annotate nextDate with @Tool and a description, the way fare is annotated.");
                return;
            }
            if (String.join(" ", m.getAnnotation(Tool.class).value()).isBlank() && m.getAnnotation(Tool.class).description().isBlank()) {
                R.fail("date_tool", "nextDate is a tool now, but it has no description, so the model does not know when to use it. Say in @Tool(\"...\") what the method gives back.");
                return;
            }
            String about = String.join(" ", m.getAnnotation(Tool.class).value()) + " " + m.getAnnotation(Tool.class).description() + " " + m.getAnnotation(Tool.class).name();
            if (about.strip().equalsIgnoreCase("nextDate")) {
                R.fail("date_tool", "The description of nextDate only repeats the name of the method, and the model sees that anyway. Say in a sentence what comes back: the date of the next given day of the week, after today.",
                        "a sentence about what comes back", about.strip());
                return;
            }
            for (Slip promise : PROMISES) {
                if (promise.in(about)) {
                    R.fail("date_tool", "The model believes the description of nextDate, and this one promises " + promise.what() + ". What comes back is the date of the next given day of the week, after today. Say that.",
                            "the date of the next given day", about.strip());
                    return;
                }
            }
            boolean weekday = WEEKDAY.matcher(about).find();
            if (!DATE.matcher(about).find() && !(weekday && NEXT.matcher(about).find() && !OTHER_SUBJECT.matcher(about).find())) {
                R.fail("date_tool", "The description of nextDate does not say that a date comes back. The model chooses its tools by their descriptions alone, so it would not ask this one for a date. Say what comes back: the date of the next given day of the week, after today.",
                        "a description that says it gives a date", about.strip());
                return;
            }
            var p = m.getParameters()[0].getAnnotation(dev.langchain4j.agent.tool.P.class);
            if (p == null || (p.value() + p.description()).isBlank()) {
                R.fail("date_tool", "The model does not know what to put in the parameter. Describe it with @P: a day of the week in English, for example SATURDAY.");
                return;
            }
            String goesIn = (p.value() + " " + p.description()).strip();
            for (Slip asked : ASKS) {
                if (asked.in(goesIn) && !reads(tools, asked.example())) {
                    R.fail("date_tool", "The description in @P asks the model for " + asked.what() + ", and your method cannot read that: nextDate(\"" + asked.example() + "\") gives no date. It reads the English name of a day. Say so, for example with SATURDAY.",
                            "a day of the week in English", goesIn);
                    return;
                }
            }
            if (!any("day", "week", "english", "\\bwhich one\\b", "\\bdin\\b").matcher(goesIn).find()) {
                R.fail("date_tool", "The description in @P speaks of something else, so the model would send that. The parameter is a day of the week in English, for example SATURDAY.",
                        "a description of a day of the week", goesIn);
                return;
            }
            R.pass("date_tool", "Java does the calendar arithmetic; the model only has to ask."
                    + (weekday ? "" : " One thing to improve: your description says that a date comes back, and not which one. It is the date of the next given day of the week, after today.")
                    + (ENGLISH.matcher(goesIn).find() ? ""
                    : " One thing to improve: say in @P that the day needs its English name, for example SATURDAY. A passenger may write SHANIVAR, and the method cannot read that."));
        });
    }

    /** The name under which the model knows the method nextDate: its own, or the one that the learner gave it in @Tool. */
    static String dateToolName() throws NoSuchMethodException {
        Tool tool = RailTools.class.getMethod("nextDate", String.class).getAnnotation(Tool.class);
        return tool == null || tool.name().isBlank() ? "nextDate" : tool.name();
    }

    /** A call of the date tool, with the parameter as the request describes it (the learner may have renamed that too). */
    static FakeOpenAi.Reply askForDate(String name, JsonNode request) {
        String parameter = "dayOfWeek";
        for (JsonNode tool : request.path("tools")) {
            if (name.equals(tool.path("function").path("name").asString())) {
                parameter = tool.path("function").path("parameters").path("properties").propertyNames().stream().findFirst().orElse(parameter);
            }
        }
        return FakeOpenAi.Reply.tool(name, "{\"" + parameter + "\": \"SATURDAY\"}");
    }

    @Test
    void toolsInService() {
        R.task("tools_in_service", () -> {
            FAKE.reset();
            String dateTool = dateToolName();
            // The model asks for the fare, then for the date, and answers when it has both results.
            FAKE.script = body -> switch (FAKE.chatRequests.size()) {
                case 1 -> FakeOpenAi.Reply.tool("fare", "{\"destination\": \"Karjat\"}");
                case 2 -> askForDate(dateTool, FAKE.chat(0));
                default -> FakeOpenAi.Reply.text("Three tickets to Karjat cost Rs 420.");
            };
            // These tools live on Monday 23 November 2026: a new RailTools() made in Desk would answer with the real date.
            RailTools given = new RailTools(Clock.fixed(Instant.parse("2026-11-23T08:00:00Z"), ZoneOffset.UTC));
            Assistant setu = Desk.assistant(OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build(), given);
            if (setu == null) {
                R.fail("tools_in_service", "Desk.assistant returned null. Build the Assistant with the builder of AiServices, and return it.");
                return;
            }
            String got;
            try {
                got = setu.chat("How much are 3 tickets to Karjat?");
            } catch (RuntimeException e) {
                if (!FAKE.chatRequests.isEmpty() && FakeOpenAi.tools(FAKE.chat(0)).containsAll(List.of("fare", dateTool))) throw e;   // the tools are there: another reason
                R.fail("tools_in_service", FAKE.chatRequests.size() > 1
                        ? "Setu has the fare tool, but not nextDate, so LangChain4j stopped when the model asked for a date. The model sees only methods with @Tool: finish the date_tool task first."
                        : "The model asked for the fare tool, but Setu has no tools, so LangChain4j stopped. AiServices.create makes a service without tools: use the builder, and give it the model and the tools.");
                return;
            }
            JsonNode first = FAKE.chat(0);
            List<String> tools = FakeOpenAi.tools(first);
            if (!tools.contains("fare") || !tools.contains(dateTool)) {
                R.fail("tools_in_service", tools.contains("fare")
                        ? "Setu has the fare tool, but not nextDate: the model sees only methods with @Tool. Finish the date_tool task first."
                        : "The model was not offered RailTools' methods. Give the builder the model and the tools.",
                        "[fare, nextDate]", tools.toString());
                return;
            }
            if (FAKE.chatRequests.size() < 2 || !FAKE.chatRequests.get(1).contains("140")) {
                R.fail("tools_in_service", "The model asked for fare(Karjat), but the result never came back to it. Let the AI Service run the tools: give them to its builder.");
                return;
            }
            if (FAKE.chatRequests.size() < 3 || !FAKE.chatRequests.get(2).contains("2026-11-28")) {
                String date;   // what the tools that were handed in answer themselves
                try {
                    date = given.nextDate("SATURDAY");
                } catch (RuntimeException e) {
                    date = R.shortError(e);
                }
                R.fail("tools_in_service", !"2026-11-28".equals(date)
                        ? "Setu has its tools, but nextDate does not give the right date yet (" + (date.isEmpty() ? "an empty text" : date) + "). Finish the date_tool task first."
                        : "Setu used other tools than the ones it was given: the check's RailTools lives on 23 November 2026, and the date came from another clock. Use the parameter tools, not a new RailTools().",
                        "2026-11-28 in the answer to nextDate(SATURDAY)", FAKE.chatRequests.size() < 3 ? "no third request" : "another date");
                return;
            }
            if (FAKE.chatRequests.size() > 3) {
                R.fail("tools_in_service", "For one question the model was called " + FAKE.chatRequests.size() + " times. Three are enough: one asks for the fare, one for the date, and one answers. Every call costs money, so ask the assistant once.", "3 calls", FAKE.chatRequests.size() + " calls");
                return;
            }
            if (!"Three tickets to Karjat cost Rs 420.".equals(got)) {
                R.fail("tools_in_service", "chat(...) should return the model's final answer, after the tool ran.", "Three tickets to Karjat cost Rs 420.", String.valueOf(got));
                return;
            }
            R.pass("tools_in_service", "The model asked, LangChain4j ran fare(\"Karjat\") in Java, and the real price went back to the model.");
        });
    }
}
