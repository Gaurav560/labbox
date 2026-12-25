package com.atlas.check;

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
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import com.atlas.BookingService;

/** Chapter 8: a tool that changes things waits for a yes, and acts for the right visitor. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch08Check {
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

    @Autowired
    BookingService bookings;

    /** The fake model books two seats for the 16:00 show, naming the visitor "Sam" (it may well guess a name). */
    static void bookTwoSeats() {
        AI.script = b -> {
            if (b.contains("\"role\":\"tool\"")) return FakeOpenAi.Reply.text("All done. Enjoy the show!");
            return FakeOpenAi.Reply.tool("bookSeats", "{\"date\":\"2026-11-28\",\"time\":\"16:00\",\"seats\":2,\"visitorName\":\"Sam\"}");
        };
    }

    JsonNode book(String visitor) throws Exception {
        String body = mvc.perform(get("/book").param("visitor", visitor).param("q", "Book two seats for the 16:00 show on 2026-11-28."))
                .andReturn().getResponse().getContentAsString();
        return JSON.readTree(body);
    }

    JsonNode confirm(String id, boolean yes) throws Exception {
        return JSON.readTree(mvc.perform(post("/book/" + id + "/confirm").param("yes", String.valueOf(yes))).andReturn().getResponse().getContentAsString());
    }

    BookingService.Booking lastBooking() {
        return bookings.bookings().get(bookings.bookings().size() - 1);
    }

    /** Is the last booking the one that the model asked for? Says so if not. */
    boolean asAskedFor(String task) {
        BookingService.Booking b = lastBooking();
        if ("2026-11-28".equals(b.date()) && "16:00".equals(b.time()) && b.seats() == 2) return true;
        R.fail(task, "a booking was made, but not the one that was asked for. Hand the date, the time and the seats on to the BookingService as they come, in the order that its method book wants.", "2 seats, 2026-11-28, 16:00", b.seats() + (b.seats() == 1 ? " seat, " : " seats, ") + b.date() + ", " + b.time());
        return false;
    }

    /** What the tool said to the model last, or an empty text. */
    static String toolSaid() {
        for (int i = AI.chatRequests.size() - 1; i >= 0; i--) {
            var said = FakeOpenAi.texts(AI.chat(i), "tool");
            if (!said.isEmpty()) return said.get(said.size() - 1);
        }
        return "";
    }

    /** The parameters of bookSeats that ask the model for a person, by their names. */
    static java.util.List<String> askedPersons(JsonNode request) {
        var out = new java.util.ArrayList<String>();
        for (JsonNode t : request.path("tools")) {
            for (var p : t.path("function").path("parameters").path("properties").properties()) {
                if (java.util.List.of("date", "time", "seats").contains(p.getKey())) continue;  // "how many seats the visitor wants" asks for no person
                String all = (p.getKey() + " " + p.getValue().path("description").asString("")).toLowerCase();
                if (java.util.regex.Pattern.compile("name|visitor|who\\b|guest|person|customer|user").matcher(all).find()) out.add(p.getKey());
            }
        }
        return out;
    }

    @Test
    void confirmBooking() {
        R.task("confirm_booking", () -> {
            AI.reset();
            bookTwoSeats();
            int before = bookings.bookings().size();
            JsonNode r = book("ria");
            if (bookings.bookings().size() > before) {
                R.fail("confirm_booking", "the seats were booked the moment the model asked, without the visitor's yes. The @Tool above bookSeats needs the attribute that the letter tool of the lesson has.");
                return;
            }
            String id = r.path("pendingId").asString("");
            if (id.isEmpty() || !r.path("pending").toString().contains("bookSeats")) {
                R.fail("confirm_booking", "GET /book should answer with the call that waits for a decision.", "pendingId and a pending bookSeats call", r.toString());
                return;
            }
            JsonNode no = confirm(id, false);
            if (bookings.bookings().size() > before) {
                R.fail("confirm_booking", "the visitor said no, but the seats were booked anyway.");
                return;
            }
            AI.reset();
            bookTwoSeats();
            JsonNode again = book("ria");
            confirm(again.path("pendingId").asString(""), true);
            if (bookings.bookings().size() != before + 1) {
                R.fail("confirm_booking", "after the visitor's yes, the booking should be made." + (toolSaid().isEmpty() ? "" : " The tool said: " + toolSaid()), "1 new booking", (bookings.bookings().size() - before) + " new bookings");
                return;
            }
            if (!asAskedFor("confirm_booking")) return;
            R.pass("confirm_booking", "The booking waited for a yes: a no booked nothing, a yes booked two seats. The model can ask; only the visitor decides.");
        });
    }

    @Test
    void toolContext() {
        R.task("tool_context", () -> {
            AI.reset();
            bookTwoSeats();
            int before = bookings.bookings().size();
            JsonNode r = book("ria");
            String id = r.path("pendingId").asString("");
            if (!id.isEmpty()) confirm(id, true);
            if (bookings.bookings().size() == before) {
                R.fail("tool_context", toolSaid().isEmpty() ? "no booking was made at all, so there is no visitor to check. Make the booking work first."
                        : "the tool stopped before it booked anything, and told the model: " + toolSaid() + " (When get(...) finds nothing under your key, it gives null. BookingController shows the key that the app uses.)", "a booking for ria", "no booking");
                return;
            }
            String who = bookings.bookings().get(bookings.bookings().size() - 1).visitor();
            if (who == null || who.isBlank()) {
                R.fail("tool_context", "the booking was made for nobody. The app puts the visitor into the tool context under one exact key: look in BookingController for its spelling.", "ria", String.valueOf(who));
                return;
            }
            if (!"ria".equals(who) && !"Sam".equals(who)) {
                R.fail("tool_context", "the booking was made for \"" + who + "\", and the app had named ria. The tool context is a map: take the one value out of it that stands under the app's key for the visitor.", "ria", who);
                return;
            }
            if (!"ria".equals(who)) {
                R.fail("tool_context", "the model chose whose booking it was (it said Sam). The name must not be one of the tool's parameters: the tool has to read the visitor from the tool context, where the app puts it.", "ria", String.valueOf(who));
                return;
            }
            var persons = askedPersons(AI.chat(0));
            if (!persons.isEmpty()) {
                R.fail("tool_context", "the booking is right, but the tool still asks the model who books: it has the parameter " + persons.get(0) + ". Remove it: the model should not even be able to try.", "date, time, seats", "date, time, seats, " + String.join(", ", persons));
                return;
            }
            if (!asAskedFor("tool_context")) return;
            AI.reset();
            bookTwoSeats();
            String second = book("meera").path("pendingId").asString("");
            if (!second.isEmpty()) confirm(second, true);
            String other = bookings.bookings().get(bookings.bookings().size() - 1).visitor();
            if (!"meera".equals(other)) {
                R.fail("tool_context", "Ria's booking is right, but then Meera asked, and the booking was not hers. Read the visitor from the tool context at every call.", "meera", String.valueOf(other));
                return;
            }
            R.pass("tool_context", "The model asked for Sam, and the booking went to Ria: the visitor comes from your app, through the tool context, and the model never sees it.");
        });
    }
}
