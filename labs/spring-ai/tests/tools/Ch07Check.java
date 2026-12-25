package com.atlas.check;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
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

/** Chapter 7: tools the model can call. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch07Check {
    static final FakeOpenAi AI = new FakeOpenAi();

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

    String ask(String q) throws Exception {
        return mvc.perform(get("/ask").param("q", q)).andReturn().getResponse().getContentAsString();
    }

    /** The fake model calls one tool if the request offers it, then answers with what the tool returned. */
    static void callTool(String name, String args) {
        AI.script = b -> {
            if (b.contains("\"role\":\"tool\"")) return FakeOpenAi.Reply.text("Here is what I found.");
            if (b.contains("\"name\":\"" + name + "\"")) return FakeOpenAi.Reply.tool(name, args);
            return FakeOpenAi.Reply.text("I do not know.");
        };
    }

    /** What the tool gave back: in the last request to the model, or, with returnDirect = true, straight to the visitor (then there is no second request). */
    static String toolResult(String answer) {
        var r = FakeOpenAi.texts(AI.chat(-1), "tool");
        return !r.isEmpty() ? r.get(r.size() - 1) : AI.chatRequests.size() == 1 && !answer.equals("I do not know.") ? answer : "";
    }

    static JsonNode tool(JsonNode req, String name) {
        for (JsonNode t : req.path("tools")) if (name.equals(t.path("function").path("name").asString())) return t.path("function");
        return null;
    }

    /** What to say when a tool has no real description. (Without one, Spring AI sends the method's name in its place.) Null when all is well. */
    static String noDescription(JsonNode fn) {
        String d = fn.path("description").asString("").strip();
        if (d.contains(" ")) return null;
        return "all that the model reads about this tool is \"" + d + "\". The tool needs a description: say in one sentence what it tells, and for which day, with @Tool(description = \"...\").";
    }

    /** Does the model read somewhere, in the tool's description or in the parameter's, how it should write the date? */
    static boolean tellsTheForm(JsonNode fn) {
        String d = (fn.path("description").asString("") + " " + fn.path("parameters").path("properties").path("date")).toLowerCase();
        return Pattern.compile("y{2,4}\\W?m{1,2}\\W?d{1,2}|\\biso\\b|iso.?8601|\\b\\d{4}-\\d{2}-\\d{2}\\b|year\\W{1,3}month\\W{1,3}day|\"format\":\"date\"").matcher(d).find();
    }

    static final String NO_FORM = "the model does not read in which form it should send the date. It may write \"next Monday\" or 30.11.2026 then, and LocalDate.parse cannot read either. Tell it the form YYYY-MM-DD in the description of the parameter.";

    /** The numbers in a tool's result, without its times and dates: in "11:00" and "2026-11-28" no seats are counted. */
    static Set<String> numbers(String result) {
        Set<String> out = new HashSet<>();
        Matcher m = Pattern.compile("\\d+").matcher(result.replaceAll("\\d{4}-\\d{2}-\\d{2}|\\d{1,2}:\\d{2}", " "));
        while (m.find()) out.add(m.group());
        return out;
    }

    @Test
    void openingHoursTool() {
        R.task("opening_hours_tool", () -> {
            AI.reset();
            callTool("openingHours", "{\"date\":\"2026-11-30\"}");
            String visitor = ask("Is the museum open on 30 November?");
            if (AI.chatRequests.isEmpty()) {
                R.fail("opening_hours_tool", "GET /ask never called the model.");
                return;
            }
            JsonNode first = AI.chat(0);
            var names = FakeOpenAi.tools(first);
            if (!names.contains("openingHours")) {
                R.fail("opening_hours_tool", names.isEmpty()
                        ? "the request offered the model no tools. Write the openingHours method with @Tool in MuseumTools, and add .tools(tools) to the prompt in AskController."
                        : "the tools are offered, but none is called openingHours. The method needs that name, and @Tool above it makes it a tool.", "openingHours", names.toString());
                return;
            }
            JsonNode fn = tool(first, "openingHours");
            if (noDescription(fn) != null) {
                R.fail("opening_hours_tool", noDescription(fn), "a sentence for the model", fn.path("description").asString("none"));
                return;
            }
            if (!fn.path("parameters").path("properties").has("date")) {
                R.fail("opening_hours_tool", "the tool needs a parameter called date: the model fills it in by this name.", "date", fn.path("parameters").path("properties").toString());
                return;
            }
            if (fn.path("parameters").path("properties").path("date").path("description").asString("").isBlank()) {
                R.fail("opening_hours_tool", "the parameter date has no description, so the model has to guess how to write a date. Tell it the form with @ToolParam(description = \"...\").", "a description such as: the date, as YYYY-MM-DD", "none");
                return;
            }
            if (!tellsTheForm(fn)) {
                R.fail("opening_hours_tool", NO_FORM, "the date, as YYYY-MM-DD", fn.path("parameters").path("properties").path("date").path("description").asString(""));
                return;
            }
            String asked = String.join(" / ", FakeOpenAi.texts(first, "user"));
            if (!asked.contains("Is the museum open on 30 November?")) {
                R.fail("opening_hours_tool", "the model was asked something else than the visitor's question. Keep the starter's .user(q).", "Is the museum open on 30 November?", asked);
                return;
            }
            String added = asked.equals("Is the museum open on 30 November?") ? ""
                    : " One remark: your app adds words of its own to the visitor's question. What the model should know every time stands better in the system message, and today's date comes from the tool today.";
            String monday = toolResult(visitor);
            if (monday.replace("\"", "").strip().matches("Done|null|")) {
                R.fail("opening_hours_tool", "the model asked for openingHours(2026-11-30), a Monday, and your tool gave nothing back. Return the sentence: what a tool only prints stays in the terminal, and the model never reads it.", "Closed ...", monday);
                return;
            }
            if (!(monday.toLowerCase().contains("closed") || monday.replace(" ", "").contains("\"open\":false"))) {
                R.fail("opening_hours_tool", "the model asked for openingHours(2026-11-30), a Monday; the answer sent back should say the museum is closed.", "Closed ...", monday);
                return;
            }
            AI.reset();
            callTool("openingHours", "{\"date\":\"2026-12-01\"}");
            String tuesday = toolResult(ask("Is the museum open on 1 December?"));
            if (tuesday.equals(monday)) {
                R.fail("opening_hours_tool", "your tool says the same for every date. It should look at the date it gets: closed on a Monday, the opening hours on any other day.", "two different answers", tuesday);
                return;
            }
            if (!tuesday.contains("10:00") || !tuesday.contains("18:00")) {
                R.fail("opening_hours_tool", "on a Tuesday the tool should give the opening hours.", "Open ... 10:00 to 18:00 ...", tuesday);
                return;
            }
            for (String[] day : new String[][]{{"2026-12-06", "a Sunday", "open"}, {"2026-12-07", "a Monday", "closed"}, {"2026-12-09", "a Wednesday", "open"}}) {
                AI.reset();
                callTool("openingHours", "{\"date\":\"" + day[0] + "\"}");
                String said = toolResult(ask("Is the museum open on " + day[0] + "?"));
                boolean open = said.contains("10:00") && said.contains("18:00"), closed = said.toLowerCase().contains("closed") || said.replace(" ", "").contains("\"open\":false");
                if (day[2].equals("open") ? open : closed) continue;
                R.fail("opening_hours_tool", day[0] + " is " + day[1] + ", and the museum is " + day[2] + " then. Closed only on a Monday, and on every Monday: ask the date for its day of the week.", day[2].equals("open") ? "Open ... 10:00 to 18:00 ..." : "Closed ...", said);
                return;
            }
            R.pass("opening_hours_tool", "The model asked for openingHours, Spring AI ran your method, and the real hours went back to the model: no more invented hours." + added);
        });
    }

    @Test
    void showTimesTool() {
        R.task("show_times_tool", () -> {
            AI.reset();
            callTool("planetariumShows", "{\"date\":\"2026-11-28\"}");
            String visitor = ask("Are there seats for the planetarium on Saturday 28 November?");
            if (AI.chatRequests.isEmpty() || !FakeOpenAi.tools(AI.chat(0)).contains("planetariumShows")) {
                R.fail("show_times_tool", "the request does not offer a tool called planetariumShows yet.", "planetariumShows", AI.chatRequests.isEmpty() ? "no request" : FakeOpenAi.tools(AI.chat(0)).toString());
                return;
            }
            JsonNode shows = tool(AI.chat(0), "planetariumShows");
            if (noDescription(shows) != null) {
                R.fail("show_times_tool", noDescription(shows), "a sentence for the model", shows.path("description").asString("none"));
                return;
            }
            if (!shows.path("parameters").path("properties").has("date")) {
                R.fail("show_times_tool", "the tool needs a parameter called date, like the first one: the model fills it in by this name.", "date", shows.path("parameters").path("properties").toString());
                return;
            }
            if (!tellsTheForm(shows)) {
                R.fail("show_times_tool", NO_FORM, "the date, as YYYY-MM-DD", shows.path("parameters").path("properties").path("date").path("description").asString("no description"));
                return;
            }
            String result = toolResult(visitor);
            if (!result.contains("16:00") || !result.contains("Black Holes") || numbers(result).isEmpty()) {
                R.fail("show_times_tool", "the tool's result should be the schedule's shows for that date, with times, titles and free seats.", "11:00 ..., 14:00 ..., 16:00 Black Holes, 11 seats", result);
                return;
            }
            if (!numbers(result).containsAll(List.of("4", "11"))) {
                R.fail("show_times_tool", "the model asked for Saturday 2026-11-28, and got the seats of another day. Pass the date that the model sends on to schedule.showsOn(...).", "11:00 Journey to the Moon, 4 seats ... 16:00 Black Holes, 11 seats", result);
                return;
            }
            if (!result.contains("14:00") || !result.contains("The Life of Stars") || !result.contains("11:00") || !result.contains("Journey to the Moon")) {
                R.fail("show_times_tool", "one of the three shows is missing. The full one belongs in the list too: only then can the model tell a visitor that the 14:00 show is booked out.", "11:00 Journey to the Moon, 14:00 The Life of Stars, 16:00 Black Holes", result);
                return;
            }
            AI.reset();
            callTool("planetariumShows", "{\"date\":\"2026-12-01\"}");
            String tuesday = toolResult(ask("Are there seats for the planetarium on Tuesday 1 December?"));
            if (!numbers(tuesday).containsAll(List.of("37", "52", "60"))) {
                R.fail("show_times_tool", "the shows of a Saturday are right, but for Tuesday 2026-12-01 the seats are not the schedule's. Pass the date that the model sends on to schedule.showsOn(...).", "16:00 Black Holes, 60 seats", tuesday);
                return;
            }
            R.pass("show_times_tool", "Three shows, with their free seats, straight from the schedule: the model can now tell a visitor that the 14:00 show is full.");
        });
    }
}
