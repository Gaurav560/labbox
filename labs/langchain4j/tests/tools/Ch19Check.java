package com.setu.check;

import java.lang.reflect.Method;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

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
            if (!about.matches("(?is).*(date|day|yyyy|calendar).*")) {
                R.fail("date_tool", "The description of nextDate speaks of something else. The model chooses its tools by their descriptions alone, so it would never ask this one for a date. Say what comes back: the date of the next given day of the week, after today.",
                        "a description that says it gives a date", about.strip());
                return;
            }
            var p = m.getParameters()[0].getAnnotation(dev.langchain4j.agent.tool.P.class);
            if (p == null || (p.value() + p.description()).isBlank()) {
                R.fail("date_tool", "The model does not know what to put in the parameter. Describe it with @P: a day of the week in English, for example SATURDAY.");
                return;
            }
            if (!(p.value() + " " + p.description()).matches("(?is).*(day|week).*")) {
                R.fail("date_tool", "The description in @P speaks of something else, so the model would send that. The parameter is a day of the week in English, for example SATURDAY.",
                        "a description of a day of the week", (p.value() + " " + p.description()).strip());
                return;
            }
            R.pass("date_tool", "Java does the calendar arithmetic; the model only has to ask.");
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
