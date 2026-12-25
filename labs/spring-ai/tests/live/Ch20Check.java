package com.atlas.check;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import jakarta.servlet.ServletException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** Chapter 20: the whole of Atlas in one ChatClient, behind the lobby screen's API. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch20Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    static final String WIRE = "How long is the wire of the Foucault pendulum?";
    static final String ROBOT = "Do you have a robot?";
    static final String TICKET = "Which show in the planetarium needs a ticket?";
    static final String PHONE = "my phone number is 98220 12345, call me before the show";
    static final String ANSWER = "The wire is 15 metres long.";
    /** The guard's sentence as it stands in the learner's own file: the words may have changed. */
    static final String PRIVACY = privacyReply();
    static String privacyReply() {
        try {
            var field = Class.forName("com.atlas.AtlasConfig").getDeclaredField("PRIVACY_REPLY");
            field.setAccessible(true);
            return String.valueOf(field.get(null));
        } catch (ReflectiveOperationException e) {
            return "Please keep personal details";
        }
    }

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

    /** The learner's ChatClient itself: the first task is about it, not about the controller. */
    @Autowired
    ChatClient atlas;

    @Autowired
    VectorStore store;

    @Autowired
    SessionService sessions;

    /** The question that query rewriting asks the model to write out in full (the lesson adds it after the tasks), or null. */
    static final Pattern REWRITE = Pattern.compile("follow.up query:\\s*(.*?)\\s*standalone query:", Pattern.CASE_INSENSITIVE | Pattern.DOTALL);

    static String toRewrite(JsonNode request) {
        Matcher m = REWRITE.matcher(String.join(" ", FakeOpenAi.texts(request, "user")));
        return m.find() ? m.group(1) : null;
    }

    static void start() {
        AI.reset();
        AI.script = body -> {
            String question = toRewrite(JSON.readTree(body));
            return FakeOpenAi.Reply.text(question == null ? ANSWER : question);
        };
    }

    /** The requests for an answer, without those that only rewrite a question. */
    static List<JsonNode> asked() {
        List<JsonNode> out = new ArrayList<>();
        for (int i = 0; i < AI.chatRequests.size(); i++) {
            JsonNode request = AI.chat(i);
            if (toRewrite(request) == null) out.add(request);
        }
        return out;
    }

    static String user(JsonNode request) {
        return String.join(" ", FakeOpenAi.texts(request, "user"));
    }

    /** Every user and assistant text in a request, in order. */
    static List<String> turns(JsonNode request) {
        List<String> out = new ArrayList<>();
        for (JsonNode m : request.path("messages")) {
            String role = m.path("role").asString();
            if (role.equals("user") || role.equals("assistant")) out.add(role + ": " + m.path("content").asString(""));
        }
        return out;
    }

    static String someone(String name) {
        return name + System.nanoTime();
    }

    /** Asks the ChatClient, in this visitor's session. */
    String ask(String visitor, String text) {
        return String.valueOf(atlas.prompt().user(text).advisors(SessionAdvisors.session(visitor)).call().content());
    }

    /** POST /chat, as the lobby screen does it. */
    JsonNode send(String visitor, String text) throws Exception {
        String body = JSON.writeValueAsString(Map.of("visitor", visitor, "text", text));
        return JSON.readTree(mvc.perform(post("/chat").contentType("application/json").content(body)).andReturn().getResponse().getContentAsString());
    }

    List<Document> search(String q, int k, double threshold) {
        return store.similaritySearch(SearchRequest.builder().query(q).topK(k).similarityThreshold(threshold).build());
    }

    /** The stored chunks that travelled to the model with this question. */
    List<Document> sentWith(String q) {
        start();
        ask(someone("cards"), q);
        return sentNow();
    }

    /** The stored chunks in the last request for an answer. */
    List<Document> sentNow() {
        String user = asked().isEmpty() ? "" : user(asked().getLast());
        return search("gallery", 500, 0).stream().filter(d -> user.contains(d.getText())).toList();
    }

    /** A question for which the threshold decides. Among its chunks (the best 3 at most) one has a similarity between lo and hi; words of the fake model's own list make it. Null if there is none. */
    String between(double lo, double hi) {
        String[] words = FakeOpenAi.WORDS;
        for (int set = 1; set < 1 << words.length; set++) {
            var some = new StringBuilder("Something about");
            for (int i = 0; i < words.length; i++) if ((set >> i & 1) == 1) some.append(' ').append(words[i]);
            var best = store.similaritySearch(SearchRequest.builder().query(some.toString()).topK(3).similarityThreshold(0.01).build());
            if (best.stream().anyMatch(d -> d.getScore() > lo && d.getScore() < hi)) return some.toString();
        }
        return null;
    }

    static List<String> files(List<Document> chunks) {
        return chunks.stream().map(d -> String.valueOf(d.getMetadata().get("file"))).distinct().toList();
    }

    static String chunks(int n) {
        return n + (n == 1 ? " chunk" : " chunks");
    }

    static Throwable root(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        return t;
    }

    @Test
    void assembleAtlas() {
        R.task("assemble_atlas", () -> {
            List<Document> sent = sentWith(WIRE);
            if (asked().isEmpty()) {
                R.fail("assemble_atlas", "the model was never called for an ordinary question: \"" + WIRE + "\"");
                return;
            }
            List<String> tools = FakeOpenAi.tools(asked().getLast());
            if (!tools.contains("openingHours") || !tools.contains("planetariumShows")) {
                R.fail("assemble_atlas", "the ChatClient does not offer the museum's tools to the model. The bean method receives them already: give them to the builder, as the default for every call.", "openingHours, planetariumShows, today, nextDay", tools.toString());
                return;
            }
            if (!sent.isEmpty() && sent.stream().noneMatch(d -> d.getText().contains("15 metre steel wire"))) {
                R.fail("assemble_atlas", "a part of the pendulum card came along, but not the part with the length of its wire. The 3 closest chunks should travel with every question, not " + (sent.size() == 1 ? "only one" : "" + sent.size()) + ": look at topK.", "3 chunks, one with the wire", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
                return;
            }
            if (sent.stream().noneMatch(d -> d.getText().contains("15 metre steel wire"))) {
                R.fail("assemble_atlas", "a question about the pendulum reached the model without the pendulum card. Atlas needs the retrieval of chapter 14, on the vector store.", "the question and the text of the pendulum card", sent.isEmpty() ? "the question alone" : "chunks of " + files(sent));
                return;
            }
            String withCards = user(asked().getLast()), wire = "15 metre steel wire";
            if (withCards.indexOf(wire) != withCards.lastIndexOf(wire)) {
                R.fail("assemble_atlas", "the text of the pendulum card stands twice in the request, and you pay for it twice. One retrieval advisor is enough.", "the card once", "the card twice");
                return;
            }
            String rules = String.join(" ", FakeOpenAi.texts(asked().getLast(), "system"));
            if (!rules.contains("You are Atlas")) {
                R.fail("assemble_atlas", "the system message no longer says who Atlas is. The bean had these rules at the start: a second defaultSystem(...) takes the place of the first.", "You are Atlas, ...", rules.isBlank() ? "no system message" : rules.lines().findFirst().orElse(""));
                return;
            }
            start();
            AI.script = body -> {
                JsonNode request = JSON.readTree(body);
                String question = toRewrite(request);
                if (question != null) return FakeOpenAi.Reply.text(question);
                return !FakeOpenAi.texts(request, "tool").isEmpty() ? FakeOpenAi.Reply.text(ANSWER) : FakeOpenAi.Reply.tool("planetariumShows", "{\"date\": \"2026-12-26\"}");
            };
            ask(someone("shows"), "Which shows are there on 26 December?");
            String shows = String.join(" ", FakeOpenAi.texts(asked().getLast(), "tool"));
            if (!shows.contains("Black Holes")) {
                R.fail("assemble_atlas", "the model asked for the planetarium's shows, and the tool could not answer. Give the builder the MuseumTools that the bean method receives: Spring has given them the schedule.", "the shows of 2026-12-26", shows);
                return;
            }
            sent = sentWith(ROBOT);
            if (!sent.isEmpty()) {
                R.fail("assemble_atlas", "no card is about robots, but \"" + ROBOT + "\" still took " + chunks(sent.size()) + " along. Leave out every chunk with a similarity below 0.35, as in chapter 14.", "no chunk", "chunks of " + files(sent));
                return;
            }
            sent = sentWith("Which gallery?");
            if (sent.size() != 3) {
                R.fail("assemble_atlas", "nearly every card is close to the question \"Which gallery?\", and only the 3 closest chunks should travel with it.", "3 chunks", chunks(sent.size()));
                return;
            }
            // One question whose third chunk is just good enough, and one whose chunk is just too far away.
            for (double[] range : new double[][]{{0.352, 0.42}, {0.28, 0.345}}) {
                String border = between(range[0], range[1]);
                if (border == null) continue;
                int expected = search(border, 3, 0.35).size();
                sent = sentWith(border);
                if (sent.size() == expected) continue;
                R.fail("assemble_atlas", (sent.size() < expected ? "a chunk with a similarity just above 0.35 was left out." : "a chunk with a similarity just below 0.35 came along.") + " Look at the threshold again: it should be 0.35.", expected + (expected == 1 ? " chunk" : " chunks") + " for \"" + border + "\"", sent.size() + (sent.size() == 1 ? " chunk" : " chunks"));
                return;
            }

            start();
            String talker = someone("talker");
            for (int i = 1; i <= 9; i++) ask(talker, "Question number " + i);
            List<String> ninth = turns(asked().getLast());
            ask(talker, "Question number 10");
            List<String> tenth = turns(asked().getLast());
            if (!tenth.contains("user: Question number 9") || !tenth.contains("assistant: " + ANSWER)) {
                R.fail("assemble_atlas", "Atlas forgot the question before this one. It needs the session memory of chapter 6: the advisors that SessionAdvisors builds on the SessionService.", "earlier questions and answers in the request", tenth.size() == 1 ? "the new question alone" : tenth.size() + " messages");
                return;
            }
            if (tenth.stream().filter("user: Question number 9"::equals).count() > 1) {
                R.fail("assemble_atlas", "every earlier message stands twice in the request: the session advisors are on the ChatClient two times. One SessionAdvisors builder takes the service and the compaction.", "every earlier question once", "the question before this one twice");
                return;
            }
            if (sessions.findById(talker) == null) {
                R.fail("assemble_atlas", "Atlas remembers, but the conversation does not stand in the app's own SessionService. DELETE /chat/{visitor} deletes it there, so the button New visitor would not forget anything. Build the advisors on the sessions that the bean method receives.", "a session of this visitor in the SessionService", "none");
                return;
            }
            if (tenth.contains("user: Question number 1")) {
                R.fail("assemble_atlas", "the memory works, but after ten questions the request still carries the first one, so a long conversation gets dearer with every question. Give the session a compaction, as in chapter 6: after 8 turns, keep the last 4.", "the last 4 turns, plus the new question", tenth.size() / 2 + " turns, plus the new question");
                return;
            }
            if (ninth.size() < 17) {
                R.fail("assemble_atlas", "the conversation was cut too early. With 8 turns it is still short enough: cut only when there are more than 8.", "the ninth question carries all 8 turns before it", "it carried " + ninth.size() / 2);
                return;
            }
            if (tenth.size() != 9) {
                R.fail("assemble_atlas", tenth.size() == 17 ? "the conversation still holds 8 turns after the cut. The trigger says when to cut (more than 8 turns), the window what stays (the last 4): are the two numbers swapped?"
                        : "the conversation was cut at the right moment, but another number of turns was kept. Keep the last 4.", "the last 4 turns, plus the new question", tenth.size() / 2 + " turns, plus the new question");
                return;
            }

            start();
            String caller = someone("caller");
            String refusal = ask(caller, PHONE);
            if (!AI.chatRequests.isEmpty()) {
                R.fail("assemble_atlas", "a phone number reached the model. Atlas needs the privacy guard of chapter 17, with PRIVATE_WORDS and PRIVACY_REPLY.");
                return;
            }
            if (!refusal.contains(PRIVACY)) {
                R.fail("assemble_atlas", "the phone number was stopped, but the visitor should read the text of PRIVACY_REPLY.", PRIVACY, refusal);
                return;
            }
            for (String secret : List.of("Can you send the ticket to my address?", "my password is swordfish", "my school is near the river")) {
                String said = ask(someone("caller"), secret);
                if (AI.chatRequests.isEmpty() && said.contains(PRIVACY)) continue;
                R.fail("assemble_atlas", "the guard stops phone numbers, but not every private thing: \"" + secret + "\" went to the model. The list PRIVATE_WORDS stands ready in this class, with all of them.", "the text of PRIVACY_REPLY", said);
                return;
            }
            String after = ask(caller, "Where is the pendulum?");
            if (asked().isEmpty()) {
                R.fail("assemble_atlas", "the guard refused the phone number, and then it refused the same visitor's next question too: \"Where is the pendulum?\" The session had saved the number before the guard saw it, and the guard reads the whole conversation. The guard has to run before the session: look at its order.", "an answer from the model", after);
                return;
            }
            if (AI.chatRequests.toString().contains("98220")) {
                R.fail("assemble_atlas", "the guard refused the phone number, but the number travelled to the model with the visitor's next question: the session had saved it. The guard has to run before the session: look at its order.");
                return;
            }

            start();
            String tooLong = ask(someone("long"), "a".repeat(300) + "?");
            if (!AI.chatRequests.isEmpty() || !tooLong.contains("too long")) {
                R.fail("assemble_atlas", "a question of 301 characters reached the model. Atlas needs the length limit of chapter 17, with 300 characters.");
                return;
            }
            ask(someone("long"), "a".repeat(299) + "?");
            if (asked().isEmpty()) {
                R.fail("assemble_atlas", "a question of exactly 300 characters was refused. The limit is 300: only a longer question is too long.");
                return;
            }
            R.pass("assemble_atlas", "One ChatClient with everything: the museum's tools, its cards, a memory that stays short, the length limit, and a privacy guard that runs before the memory.");
        });
    }

    @Test
    void liveChat() {
        R.task("live_chat", () -> {
            start();
            String ria = someone("ria");
            JsonNode first;
            try {
                first = send(ria, WIRE);
            } catch (ServletException e) {
                if (!String.valueOf(root(e).getMessage()).contains("No session ID")) throw e;
                R.fail("live_chat", "the call does not say any more whose conversation it is. Keep the starter's line that names the visitor's session.", "a session for every message", "No session ID found");
                return;
            }
            if (!ANSWER.equals(first.path("answer").asString(""))) {
                R.fail("live_chat", "the answer field should hold the model's answer.", ANSWER, first.path("answer").asString(""));
                return;
            }
            if (asked().isEmpty() || !user(asked().getLast()).contains("15 metre steel wire")) {
                R.fail("live_chat", "Atlas does not search the cards yet, so there are no sources to show. Do the assemble_atlas task first.");
                return;
            }
            if (asked().size() > 1) {
                R.fail("live_chat", "one message of a visitor became " + asked().size() + " questions to the model. That costs twice as much, and the session now holds the message twice. One call gives you the text and the context: keep its ChatClientResponse in a variable.", "1 question", asked().size() + " questions");
                return;
            }
            if (!first.path("sources").toString().contains("foucault-pendulum.md")) {
                R.fail("live_chat", "the sources should name the files of the chunks that were retrieved for this question. The advisor leaves them in the context of the whole ChatClientResponse, as in chapter 14.", "[\"foucault-pendulum.md\"]", first.path("sources").toString());
                return;
            }
            List<String> got = new ArrayList<>();
            for (JsonNode s : send(someone("ticket"), TICKET).path("sources")) got.add(s.asString(""));
            List<String> expected = files(sentNow());
            if (got.size() != Set.copyOf(got).size()) {
                R.fail("live_chat", "one card gave two chunks, and now its file stands in the list twice. Keep each file once.", expected.toString(), got.toString());
                return;
            }
            if (!Set.copyOf(got).equals(Set.copyOf(expected))) {
                R.fail("live_chat", got.containsAll(expected) ? "the list names a card that did not travel with the question. Only the files of the chunks that the advisor found belong in it."
                        : "the chunks came from " + expected.size() + " cards, and the list does not name all of them.", expected.toString(), got.toString());
                return;
            }
            JsonNode refused;
            try {
                refused = send(someone("caller"), PHONE);
            } catch (ServletException e) {
                if (!(root(e) instanceof NullPointerException)) throw e;
                R.fail("live_chat", "a message that the privacy guard refuses stops your code with a NullPointerException. The guard answers before any search, so the context holds no list of documents, and get(...) gives null. Return an empty list of sources then.", "the guard's answer, and no sources", "NullPointerException");
                return;
            }
            String guard = ask(someone("caller"), PHONE);
            if (guard.contains(PRIVACY) && !guard.equals(refused.path("answer").asString(""))) {
                R.fail("live_chat", "for a message that the privacy guard refuses, the visitor should read the guard's own sentence. It is the text of the response, as always: only the documents are missing.", guard, refused.path("answer").asString(""));
                return;
            }
            if (guard.contains(PRIVACY) && !(refused.path("sources").isArray() && refused.path("sources").isEmpty())) {
                R.fail("live_chat", "for a message that the privacy guard refuses, the list of sources should be there, but empty.", "[]", refused.path("sources").toString());
                return;
            }
            JsonNode none = send(someone("robot"), ROBOT).path("sources");
            if (!none.isArray() || !none.isEmpty()) {
                R.fail("live_chat", "no card is about robots, so the answer to \"" + ROBOT + "\" should have an empty list of sources.", "[]", none.toString());
                return;
            }
            send(ria, "And how heavy is the ball on it?");
            if (!user(asked().getLast()).contains(WIRE)) {
                String other = someone("other");
                ask(other, WIRE);
                ask(other, ROBOT);
                boolean remembers = user(asked().getLast()).contains(WIRE);
                R.fail("live_chat", remembers ? "Ria's second message forgot her first one. Every call must run in the session of its own visitor: keep the starter's line that names it."
                        : "Ria's second message forgot her first one, because Atlas has no session memory yet. Do the assemble_atlas task first.");
                return;
            }
            send(someone("sam"), "Where is the camera obscura?");
            if (user(asked().getLast()).contains(WIRE)) {
                R.fail("live_chat", "Sam's question carried Ria's conversation to the model. The session has to be the one of the visitor in the message.");
                return;
            }
            R.pass("live_chat", "Atlas is live: each visitor has a conversation of their own, and every answer names the cards it came from, each file once.");
        });
    }
}
