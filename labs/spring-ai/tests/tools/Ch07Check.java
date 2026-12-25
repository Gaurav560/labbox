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

    static Pattern any(String... forms) {
        return Pattern.compile(String.join("|", forms), Pattern.CASE_INSENSITIVE);
    }

    // The descriptions are the learner's own sentences, so the check looks for the idea, in whatever words: what this tool tells, and how the date has to be written.
    static final Pattern HOURS = any("\\bopen", "\\bclos", "\\bhours\\b", "\\btimings?\\b", "\\bvisit", "\\bwhen\\b", "\\bkhul", "\\bband\\b"), SHOWS = any("planetar", "\\bshows?\\b", "\\bdome\\b", "\\bfilms?\\b", "\\bmovies?\\b", "\\bstars?\\b", "\\bseats?\\b", "\\bprogramme?\\b");
    /** The words of the two tools that were there before, and of a description that nobody has written yet. */
    static final Pattern OTHER_TOOL = any("today's date", "\\bnext given day\\b", "\\btodo\\b");

    /** What to say when a tool has no real description, or the one of another tool. (Without one, Spring AI sends the method's name in its place.) Null when all is well. */
    static String noDescription(JsonNode fn, Pattern subject, Pattern othersSubject, String tells) {
        String d = fn.path("description").asString("").strip();
        if (d.contains(" ") && (subject.matcher(d).find() || !othersSubject.matcher(d).find() && !OTHER_TOOL.matcher(d).find())) return null;
        if (d.contains(" ")) return "the description of this tool speaks of something else, and the model believes it: it would not ask this tool for " + tells + ". Say in one sentence what it tells, and for which day.";
        return "all that the model reads about this tool is \"" + d + "\". The tool needs a description: say in one sentence what it tells, and for which day, with @Tool(description = \"...\").";
    }

    /** A remark for a description in which the subject was not found: the check may not know the learner's word for it. */
    static String unsure(JsonNode fn, Pattern subject, String tells) {
        return subject.matcher(fn.path("description").asString("")).find() ? "" : " One thing to look at: Check did not find " + tells + " in your description of the tool. The model chooses a tool by this text alone, so it has to say what the tool tells.";
    }

    /** Does the model read somewhere, in the tool's description or in the parameter's, how it should write the date? "yes"; "perhaps" (year, month and day, and no word about what stands between them); or "no". */
    static String dateForm(JsonNode fn) {
        String d = (fn.path("description").asString("") + " " + fn.path("parameters").path("properties").path("date")).toLowerCase().replaceAll("[\\u2010-\\u2015]", "-").replaceAll("\\\\n|\\s+", " ");
        if (any("y{3,4}-m{1,2}-d{1,2}", "(?<!\\d)\\d{4}-\\d\\d-\\d\\d(?!\\d)", "\\biso\\b", "iso.?8601", "%y-%m-%d", "\"format\":\"date\"").matcher(d).find()) return "yes";
        Matcher m = Pattern.compile("y{4}(\\W{1,3})m{2}(\\W{1,3})d{2}|\\byear\\b(.{1,30}?)\\bmonth\\b(.{1,30}?)\\bday\\b").matcher(d);
        if (!m.find() || (m.group(1) + m.group(2) + m.group(3) + m.group(4)).replace("null", "").matches(".*[/.].*")) return "no";
        return any("hyphen", "\\bdash", "\\bminus\\b", "year-month", "by -", "[\"'(]-[\"')]").matcher(d).find() ? "yes" : "perhaps";
    }

    static String noForm(JsonNode fn) {
        String d = fn.path("description").asString("") + " " + fn.path("parameters").path("properties").path("date").path("description").asString("");
        return any("\\b[dmy]{2,4}[/. -]?[dmy]{2,4}[/. -]?[dmy]{2,4}\\b", "\\d{1,4}[/.]\\d{1,2}[/.]\\d{1,4}").matcher(d).find()
                ? "your description asks the model for another form of the date than your method can read. LocalDate.parse reads only YYYY-MM-DD: the year first, and a hyphen between the parts."
                : "the model does not read in which form it should send the date. It may write \"next Monday\" or 30.11.2026 then, and LocalDate.parse cannot read either. Tell it the form YYYY-MM-DD in the description of the parameter.";
    }

    static String remark(String form) {
        return form.equals("yes") ? "" : " One thing to improve: your description names year, month and day, and not what stands between them. LocalDate.parse reads only the form 2026-11-30: with an example like that, no model can miss it.";
    }

    /** The museum is closed, or it is open from ten to six, in the words that people use for it. */
    static final Pattern CLOSED = any("\\bclosed\\b", "\\bclosing day\\b", "\\bshut\\b", "(\\bnot|n['\u2019]t) open\\b(?! (before|after|until|till))", "\\bband\\b", "\"open\" ?: ?false"), FROM_TEN = any("\\b10[:.]00\\b", "\\b10 ?(h\\b|am\\b|a\\.m\\.|o'clock)", "\\bten\\b", "\\b10 ?(-|to|until|till) ?18\\b"),
            TO_SIX = any("\\b18[:.]00\\b", "\\b18 ?h\\b", "\\b6([:.]00)? ?(pm\\b|p\\.m\\.)", "\\bsix\\b", "\\b10 ?(-|to|until|till) ?18\\b");

    static boolean openTenToSix(String said) {
        return FROM_TEN.matcher(said).find() && TO_SIX.matcher(said).find();
    }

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
            String nothing = noDescription(fn, HOURS, SHOWS, "the opening hours");
            if (nothing != null) {
                R.fail("opening_hours_tool", nothing, "a sentence for the model", fn.path("description").asString("none"));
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
            String form = dateForm(fn);
            if (form.equals("no")) {
                R.fail("opening_hours_tool", noForm(fn), "the date, as YYYY-MM-DD", fn.path("parameters").path("properties").path("date").path("description").asString(""));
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
            if (!CLOSED.matcher(monday).find()) {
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
            if (!openTenToSix(tuesday)) {
                R.fail("opening_hours_tool", "on a Tuesday the tool should give the opening hours.", "Open ... 10:00 to 18:00 ...", tuesday);
                return;
            }
            for (String[] day : new String[][]{{"2026-12-06", "a Sunday", "open"}, {"2026-12-07", "a Monday", "closed"}, {"2026-12-09", "a Wednesday", "open"}}) {
                AI.reset();
                callTool("openingHours", "{\"date\":\"" + day[0] + "\"}");
                String said = toolResult(ask("Is the museum open on " + day[0] + "?"));
                boolean open = openTenToSix(said), closed = CLOSED.matcher(said).find();
                if (day[2].equals("open") ? open : closed) continue;
                R.fail("opening_hours_tool", day[0] + " is " + day[1] + ", and the museum is " + day[2] + " then. Closed only on a Monday, and on every Monday: ask the date for its day of the week.", day[2].equals("open") ? "Open ... 10:00 to 18:00 ..." : "Closed ...", said);
                return;
            }
            R.pass("opening_hours_tool", "The model asked for openingHours, Spring AI ran your method, and the real hours went back to the model: no more invented hours." + added + unsure(fn, HOURS, "the opening hours") + remark(form));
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
            String nothing = noDescription(shows, SHOWS, HOURS, "the shows");
            if (nothing != null) {
                R.fail("show_times_tool", nothing, "a sentence for the model", shows.path("description").asString("none"));
                return;
            }
            if (!shows.path("parameters").path("properties").has("date")) {
                R.fail("show_times_tool", "the tool needs a parameter called date, like the first one: the model fills it in by this name.", "date", shows.path("parameters").path("properties").toString());
                return;
            }
            String form = dateForm(shows);
            if (form.equals("no")) {
                R.fail("show_times_tool", noForm(shows), "the date, as YYYY-MM-DD", shows.path("parameters").path("properties").path("date").path("description").asString("no description"));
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
            R.pass("show_times_tool", "Three shows, with their free seats, straight from the schedule: the model can now tell a visitor that the 14:00 show is full." + unsure(shows, SHOWS, "the shows") + remark(form));
        });
    }
}
