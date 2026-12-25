package com.atlas.check;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import jakarta.servlet.ServletException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.MessageType;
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

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** Chapter 20: the whole of Atlas in one ChatClient, behind the lobby screen's API. */
@SpringBootTest
@AutoConfigureMockMvc
class Ch20Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static {
        // More exhibits, and a piece of each follow-up question: alone, such a question finds nothing.
        List<String> words = new ArrayList<>(List.of(FakeOpenAi.WORDS));
        words.addAll(List.of("on the moon", "chandrayaan", "prism", "solar tree"));
        AI.words = words.toArray(String[]::new);
        AI.asides = new String[]{"it land there", "did the rover drive", "is the ball?", "long was it", "found that out", "is it made of"};
    }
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

    /** A message of a visitor, the same question in full, Atlas's answer to it, and the earlier texts of the conversation that say what it is about. */
    record Said(String text, String full, String answer, String... about) {
        static Said plain(String text) { return new Said(text, text, ANSWER); }
        boolean followUp() { return !text.equals(full); }
    }

    /** What a visitor has just said. */
    static volatile Said now = Said.plain("");

    /** Does Atlas itself offer the museum's tools? */
    static volatile boolean tooled;

    /** Whoever solved the task rewrite_query asks the model to write a question out in full, before the search. Such a small call has none of the museum's tools. (Atlas's rules can stand in it: some hand the whole prompt on. As long as Atlas has no tools either, they tell the two apart.) */
    static boolean small(JsonNode request) {
        return FakeOpenAi.tools(request).isEmpty() && (tooled || !String.join(" ", FakeOpenAi.texts(request, "system")).contains("friendly visitor guide"));
    }

    /** All that the model reads in a request, in small letters and with single spaces. */
    static String everything(JsonNode request) {
        StringBuilder b = new StringBuilder();
        for (JsonNode m : request.path("messages")) b.append(m.path("content").asString("")).append(' ');
        return plain(b.toString());
    }

    /** What came with the visitor's newest message: that message, what stands directly before it (some put the cards there), all that follows, and Atlas's rules. Not the conversation. */
    static String newest(JsonNode request) {
        List<JsonNode> all = new ArrayList<>();
        for (JsonNode m : request.path("messages")) all.add(m);
        int from = all.size() - 1;
        while (from > 0 && !all.get(from).path("role").asString("").equals("user")) from--;
        while (from > 0 && Set.of("user", "system").contains(all.get(from - 1).path("role").asString(""))) from--;
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < all.size(); i++) if (i >= from || all.get(i).path("role").asString("").equals("system")) b.append(all.get(i).path("content").asString("")).append(' ');
        return b.toString();
    }

    static String plain(String s) {
        return s.replaceAll("\\s+", " ").strip().toLowerCase();
    }

    /** Does this text say what the visitor's message is about? A message that needs no conversation always does. */
    static boolean tells(String read, Said said) {
        return !said.followUp() || read.contains(plain(said.full())) || Arrays.stream(said.about()).anyMatch(a -> read.contains(plain(a)));
    }

    /** The answer to a small call: the visitor's question, written out in full if the request tells what it is about. Who asks for a record gets one. */
    static FakeOpenAi.Reply writtenOut(JsonNode request) {
        return FakeOpenAi.Reply.text(inShape(request, tells(everything(request), now) ? now.full() : now.text()));
    }

    /** The text alone, or, when the request holds a JSON schema, a value that fits it, with the text in every field for a text. */
    static String inShape(JsonNode request, String text) {
        JsonNode schema = request.path("response_format").path("json_schema").path("schema");
        if (schema.isMissingNode()) {
            for (JsonNode m : request.path("messages")) {
                String s = m.path("content").asString("");
                int at = s.indexOf("\"$schema\""), from = at < 0 ? -1 : s.lastIndexOf('{', at), depth = 0;
                for (int i = Math.max(from, 0); from >= 0 && i < s.length(); i++) {
                    depth += s.charAt(i) == '{' ? 1 : s.charAt(i) == '}' ? -1 : 0;
                    if (depth == 0) { schema = JSON.readTree(s.substring(from, i + 1)); break; }
                }
            }
        }
        return schema.isMissingNode() ? text : JSON.writeValueAsString(sample(schema, text));
    }

    static Object sample(JsonNode schema, String text) {
        return switch (schema.path("type").asString("string")) {
            case "object" -> {
                Map<String, Object> out = new LinkedHashMap<>();
                for (var p : schema.path("properties").properties()) out.put(p.getKey(), sample(p.getValue(), text));
                yield out;
            }
            case "array" -> List.of(sample(schema.path("items"), text));
            case "boolean" -> true;
            case "integer", "number" -> 1;
            default -> schema.path("enum").isEmpty() ? text : schema.path("enum").get(0).asString("");
        };
    }

    static void start() {
        AI.reset();
        AI.script = body -> {
            JsonNode request = JSON.readTree(body);
            return small(request) ? writtenOut(request) : FakeOpenAi.Reply.text(ANSWER);
        };
    }

    /** The requests for an answer, without the small calls. (An unfinished Atlas has neither its rules nor its tools: then the last request counts.) */
    static List<JsonNode> asked() {
        List<JsonNode> out = new ArrayList<>();
        for (int i = 0; i < AI.chatRequests.size(); i++) if (!small(AI.chat(i))) out.add(AI.chat(i));
        return out.isEmpty() && !AI.chatRequests.isEmpty() ? List.of(AI.chat(-1)) : out;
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

    /** Code that never comes back would take the time of all tasks. */
    static class Endless extends RuntimeException {
        Endless(String text) {
            super("your code did not come back within 30 seconds for the message \"" + text + "\". Is there a loop in it that never ends?");
        }
    }

    /** The first message that never got an answer. Its thread still runs and asks the stand-in, so nothing after it can be judged. */
    static volatile Endless stuck;

    static <T> T inTime(String text, Callable<T> work) throws Exception {
        if (stuck != null) throw stuck;
        FutureTask<T> task = new FutureTask<>(work);
        Thread thread = new Thread(task, "visitor");
        thread.setDaemon(true);
        thread.start();
        try {
            return task.get(30, TimeUnit.SECONDS);
        } catch (TimeoutException e) {
            throw stuck = new Endless(text);
        } catch (ExecutionException e) {
            if (e.getCause() instanceof Error error) throw error;
            throw (Exception) e.getCause();
        }
    }

    void task(String id, R.Check check) {
        R.task(id, () -> {
            try {
                AI.reset();
                try {
                    ask(someone("early"), "Good morning, Atlas!");
                } catch (RuntimeException | StackOverflowError e) {
                    if (e instanceof Endless) throw e;    // what else goes wrong comes up again below, with a better message
                }
                tooled = AI.chatRequests.stream().anyMatch(r -> !FakeOpenAi.tools(JSON.readTree(r)).isEmpty());
                check.run();
            } catch (Endless e) {
                R.fail(id, e.getMessage());
            }
        });
    }

    /** Asks the ChatClient, in this visitor's session. */
    String ask(String visitor, String text) throws Exception {
        now = Said.plain(text);
        return inTime(text, () -> answered(visitor, text));
    }

    String answered(String visitor, String text) {
        return String.valueOf(atlas.prompt().user(text).advisors(SessionAdvisors.session(visitor)).call().content());
    }

    /** POST /chat, as the lobby screen does it. */
    JsonNode send(String visitor, String text) throws Exception {
        return send(visitor, Said.plain(text));
    }

    JsonNode send(String visitor, Said said) throws Exception {
        now = said;
        String body = JSON.writeValueAsString(Map.of("visitor", visitor, "text", said.text()));
        return inTime(said.text(), () -> posted(body));
    }

    JsonNode posted(String body) throws Exception {
        return JSON.readTree(mvc.perform(post("/chat").contentType("application/json").content(body)).andReturn().getResponse().getContentAsString());
    }

    List<Document> search(String q, int k, double threshold) {
        return store.similaritySearch(SearchRequest.builder().query(q).topK(k).similarityThreshold(threshold).build());
    }

    /** The stored chunks that travelled to the model with this question. */
    List<Document> sentWith(String q) throws Exception {
        start();
        ask(someone("cards"), q);
        return sentNow();
    }

    /** The stored chunks in the last request for an answer. */
    List<Document> sentNow() {
        String read = asked().isEmpty() ? "" : newest(asked().getLast());
        return search("gallery", 500, 0).stream().filter(d -> read.contains(d.getText())).toList();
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

    static List<String> texts(JsonNode list) {
        List<String> out = new ArrayList<>();
        for (JsonNode one : list) out.add(one.asString(""));
        return out;
    }

    /** The texts that the vector store has searched for. */
    static List<String> searched() {
        List<String> out = new ArrayList<>();
        for (String body : AI.embeddingRequests) {
            JsonNode input = JSON.readTree(body).path("input");
            if (input.isArray()) out.addAll(texts(input));
            else out.add(input.asString(""));
        }
        return out;
    }

    /** The small call of some goes through Atlas itself. Its length limit refuses it, and then the search looks for the sentence of the guard. */
    static final String THROUGH_ATLAS = "the search got a sentence of Atlas's own guard: \"That question is too long for me\". So a call to the model comes before the search, and it goes through Atlas itself, with all its rules and its length limit. Give this small call a ChatClient of its own, with nothing in it.";

    static boolean guardSearched() {
        return searched().stream().anyMatch(t -> t.contains("too long for me"));
    }

    static Throwable root(Throwable t) {
        while (t.getCause() != null && t.getCause() != t) t = t.getCause();
        return t;
    }

    @Test
    void assembleAtlas() {
        task("assemble_atlas", () -> {
            List<Document> sent = sentWith(WIRE);
            if (asked().isEmpty()) {
                R.fail("assemble_atlas", "the model was never called for an ordinary question: \"" + WIRE + "\"");
                return;
            }
            if (guardSearched()) {
                R.fail("assemble_atlas", THROUGH_ATLAS);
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
            String withCards = newest(asked().getLast()), wire = "15 metre steel wire";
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
                if (small(request)) return writtenOut(request);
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
            if (!tenth.contains("user: Question number 9") && tenth.stream().anyMatch(t -> t.startsWith("user: ") && t.contains("Question number 9"))) {
                R.fail("assemble_atlas", "Atlas remembers its earlier questions, but together with the cards that came along with each of them. So every later question pays for the old cards again. The search ran before the session saved the message: look at the order of your advisors.", "earlier questions in the request, as the visitor asked them", "earlier questions with their cards");
                return;
            }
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
        task("live_chat", () -> {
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
            if (guardSearched()) {
                R.fail("live_chat", THROUGH_ATLAS);
                return;
            }
            if (asked().size() > 1) {
                R.fail("live_chat", "one message of a visitor became " + asked().size() + " questions to the model. That costs twice as much, and the session now holds the message twice. One call gives you the text and the context: keep its ChatClientResponse in a variable.", "1 question", asked().size() + " questions");
                return;
            }
            if (asked().isEmpty() || !newest(asked().getLast()).contains("15 metre steel wire")) {
                R.fail("live_chat", "Atlas does not search the cards yet, so there are no sources to show. Do the assemble_atlas task first.");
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

    // ---------- rewrite_query: whole conversations, message by message ----------

    static Said first(String text, String answer) {
        return new Said(text, text, answer);
    }

    static final Said MOON = first("What did India find on the Moon?", "Chandrayaan-3 found sulphur in the soil of the Moon.");
    static final Said LANDED = new Said("And when did it land there?", "When did Chandrayaan-3 land on the Moon?", "Vikram landed on 23 August 2023.", MOON.text(), MOON.answer());
    static final Said DROVE = new Said("How far did the rover drive?", "How far did the rover of Chandrayaan-3 drive on the Moon?", "Pragyan drove about 100 metres.",
            MOON.text(), MOON.answer(), LANDED.full(), LANDED.answer());
    static final Said SWINGS = first("How long is the wire of the Foucault pendulum?", "The wire of the pendulum is 15 metres long.");
    static final Said BALL = new Said("And how heavy is the ball?", "How heavy is the ball of the Foucault pendulum?", "The ball weighs 25 kilograms.", SWINGS.text(), SWINGS.answer());
    static final Said NOTHING = first(ROBOT, "I do not know of one.");

    /** What the second visitor talks about: another one of these with every Check. */
    static Said[] anotherSubject() {
        String[][] all = {
                {"What did the dinosaur Rajasaurus eat?", "Rajasaurus ate meat.", "How long was it?", "How long was the dinosaur Rajasaurus?", "About nine metres."},
                {"What does the big prism do with white light?", "The prism makes a rainbow of it.", "Who found that out?", "Who found out what a prism does with white light?", "Isaac Newton, in 1666."},
                {"Where does the solar tree get its electricity from?", "The leaves of the solar tree are solar panels.", "And what is it made of?", "What is the solar tree made of?", "It is made of steel."}};
        String[] s = all[ThreadLocalRandom.current().nextInt(all.length)];
        return new Said[]{first(s[0], s[1]), new Said(s[2], s[3], s[4], s[0], s[1])};
    }

    static final Set<String> MUSEUM_TOOLS = Set.of("today", "nextDay", "openingHours", "planetariumShows");

    /** The texts of the chunks that belong to the visitor's question. */
    static volatile List<String> cards = List.of();

    static boolean holdsCard(String read, String card) {
        return read.contains(plain(card.substring(0, Math.min(60, card.length()))));
    }

    static boolean twice(String read, String card) {
        String begin = plain(card.substring(0, Math.min(60, card.length())));
        return read.indexOf(begin) != read.lastIndexOf(begin);
    }

    /** Does the last message of the visitor's side hold the conversation itself? Then it is a small call, too, but one through Atlas with all its rules and tools. */
    static boolean conversationInside(JsonNode request) {
        List<String> user = FakeOpenAi.texts(request, "user");
        return now.followUp() && !user.isEmpty() && Arrays.stream(now.about()).anyMatch(a -> plain(user.getLast()).contains(plain(a)));
    }

    /** Some give the model a search of its own, as one more tool. The stand-in uses it once, when the card is not there yet. */
    static FakeOpenAi.Reply searchesItself(JsonNode request) {
        JsonNode messages = request.path("messages");
        String read = everything(request), with = plain(newest(request));
        if (!messages.path(messages.size() - 1).path("role").asString("").equals("user") || cards.stream().anyMatch(c -> holdsCard(with, c))) return null;
        for (JsonNode tool : request.path("tools")) {
            String name = tool.path("function").path("name").asString("");
            if (!MUSEUM_TOOLS.contains(name)) return FakeOpenAi.Reply.tool(name, JSON.writeValueAsString(sample(tool.path("function").path("parameters"), tells(read, now) ? now.full() : now.text())));
        }
        return null;
    }

    static String quoted(List<String> texts) {
        return texts.isEmpty() ? "nothing" : "\"" + cut(String.join("\", \"", texts)) + "\"";
    }

    static String cut(String s) {
        String one = s.replaceAll("\\s+", " ").strip();
        return one.length() > 200 ? one.substring(0, 200) + "..." : one;
    }

    /** The end of a request, as it was written: there stands what came last. */
    static String endOf(JsonNode request) {
        List<String> all = new ArrayList<>();
        for (JsonNode m : request.path("messages")) if (!m.path("role").asString("").equals("system")) all.add(m.path("content").asString(""));
        String one = String.join(" ", all).replaceAll("\\s+", " ").strip();
        return one.length() > 200 ? "..." + one.substring(one.length() - 200) : one;
    }

    /** The newest message of the visitor's side in a request. */
    static String newestMessage(JsonNode request) {
        List<String> user = FakeOpenAi.texts(request, "user");
        return user.isEmpty() ? "nothing" : cut(user.getLast());
    }

    static boolean no(String message, String expected, String actual) {
        R.fail("rewrite_query", message, expected, actual);
        return false;
    }

    int smallCalls;

    /** Sends one message, and compares the cards that came along with those of the full question. False: the reason is printed already. */
    boolean understood(String visitor, Said said, List<Said> before) throws Exception {
        List<Document> chunks = search(said.full(), 3, 0.35);
        cards = chunks.stream().map(Document::getText).toList();
        List<String> expected = files(chunks);
        AI.chatRequests.clear();
        AI.embeddingRequests.clear();
        String own = " Give the small call a ChatClient of its own, with nothing in it.";
        JsonNode reply;
        try {
            reply = send(visitor, said);
        } catch (ServletException e) {
            Throwable root = root(e);
            if (root instanceof StackOverflowError) return no("the small call runs through Atlas itself. Atlas searches before every call, the search makes a small call, this one goes to Atlas, which searches again: it never ends." + own, "an answer to \"" + said.text() + "\"", "StackOverflowError");
            if (!String.valueOf(root.getMessage()).contains("No session ID"))
                return no("your code stopped with " + root.getClass().getSimpleName() + (root.getMessage() == null ? "" : ": " + cut(root.getMessage())), "an answer to \"" + said.text() + "\"", root.getClass().getSimpleName());
            return no("a call to the model does not say whose conversation it is. The small call was made with Atlas's own builder, and there the session advisors are waiting already." + own, "an answer to \"" + said.text() + "\"", "No session ID found");
        }
        List<JsonNode> small = new ArrayList<>(), big = new ArrayList<>();
        for (int i = 0; i < AI.chatRequests.size(); i++) (small(AI.chat(i)) || conversationInside(AI.chat(i)) ? small : big).add(AI.chat(i));
        List<String> searched = searched(), got = texts(reply.path("sources"));
        String read = big.isEmpty() ? "" : plain(newest(big.getLast())), answer = reply.path("answer").asString("").strip();
        String asked = "\"" + said.text() + "\"";
        smallCalls = Math.max(smallCalls, small.size());

        if (searched.stream().anyMatch(t -> t.contains("too long for me"))) return no(THROUGH_ATLAS, "a search for \"" + said.full() + "\"", quoted(searched));
        if (small.stream().anyMatch(r -> !small(r))) return no("the small call went through Atlas itself: with its rules, its tools and its search, and into a session. That makes it dear, and it stands in a conversation where nobody has said it." + own, "one small call, and one question to Atlas", "two questions to Atlas");
        if (big.isEmpty()) return no("the visitor's message " + asked + " never reached Atlas" + (small.isEmpty() ? "." : ". Only the small call was made. It writes a question out, and nobody answers it."), "one question to Atlas", "none");
        long questions = big.stream().filter(r -> r.path("messages").path(r.path("messages").size() - 1).path("role").asString("").equals("user")).count();
        if (questions > 1) return no("one message of a visitor became " + questions + " questions to Atlas. That costs twice as much, and the session now holds more than the visitor said." + own, "1 question", questions + " questions");

        boolean carried = expected.stream().allMatch(f -> chunks.stream().anyMatch(d -> f.equals(d.getMetadata().get("file")) && holdsCard(read, d.getText())));
        boolean reached = !expected.isEmpty() || read.contains(plain(said.text())) || read.contains(plain(said.full()));
        if (cards.stream().anyMatch(c -> twice(read, c))) return no("the card came along twice with " + asked + ", and you pay for it twice. Is the old search still there, beside the new one? Or do two lists of results hold the same chunk?", "each card once", "the card " + expected + " twice");
        if (carried && reached && Set.copyOf(got).equals(Set.copyOf(expected)) && answer.equals(said.answer())) return true;

        List<String> extra = got.stream().filter(f -> !expected.contains(f)).distinct().toList();
        if (carried && !extra.isEmpty()) {
            List<String> earlier = new ArrayList<>();
            for (Said b : before) earlier.addAll(files(search(b.full(), 3, 0.35)));
            if (extra.stream().anyMatch(earlier::contains))
                return no((expected.isEmpty() ? "no card is close to " + asked + ", and yet a card of the conversation before came along."
                        : "with " + asked + " the visitor has changed the subject, and a card of the subject before came along.") + " The model reads it, pays for it, and may answer from it. The search got: " + quoted(searched) + ".", expected.toString(), got.toString());
            return no("cards came along that are not close enough to " + asked + ". The limits of assemble_atlas hold for the new search, too: the 3 closest chunks, each with a similarity of at least 0.35.", expected.toString(), got.toString());
        }
        if (!reached) return no("no card is close to " + asked + ", and then the question itself did not reach the model any more. Atlas has tools as well: what no card knows, a tool may know (\"What shows are there that day?\"). Without cards, the question goes on alone.", "the visitor's question", newestMessage(big.getLast()));
        if (!carried) {
            if (!said.followUp()) return no(before.isEmpty() && small.isEmpty() ? asked + " is no follow-up, and no card came along with it. That is the search of assemble_atlas: look at the result of that task first."
                    : asked + " needs no conversation, and it reached the model without its card. The search got: " + quoted(searched) + ".", "the card " + expected, "no card");
            if (small.stream().anyMatch(r -> tells(everything(r), said))) {
                if (searched.stream().noneMatch(s -> plain(s).contains(plain(said.full())))) return no("the model wrote the question out in full, as \"" + said.full() + "\", but the search got " + quoted(searched) + ". Search with the text that the small call gives back.", "a search for \"" + said.full() + "\"", quoted(searched));
                return no("the search for \"" + said.full() + "\" found the right card, but the question reached the model without it. So Atlas still cannot answer.", "the question and the card " + expected, newestMessage(big.getLast()));
            }
            if (!small.isEmpty()) return no("a small call came before the search for " + asked + ", but nothing in it says what the visitor is talking about, so the model could only send the sentence back. It has to read the conversation, " + (before.size() > 1 ? "and more of it than the last message." : "not only the new message.") + " (An advisor that runs before the session does not see the earlier messages.)", "the conversation, and then the new message", endOf(small.getLast()));
            String with = newest(big.getLast());
            List<String> others = files(search("gallery", 500, 0).stream().filter(d -> with.contains(d.getText())).toList());
            if (!others.isEmpty()) return no("with " + asked + " another card came along, and not the right one. The search got " + quoted(searched) + ". What the visitor means stands in the conversation, and a card with a similarity below 0.35 has to stay behind.", "the card " + expected, "the card " + others);
            if (!got.isEmpty()) return no("the list of sources names " + got + ", but that card did not reach the model with " + asked + ". Atlas has to answer without it, and the visitor reads a source that nobody used. The search got " + quoted(searched) + ".", "the card " + expected + " with the question", newestMessage(big.getLast()));
            return no(searched.stream().anyMatch(s -> plain(s).equals(plain(said.text()))) ? "the search got " + asked + ", word for word. Nobody can tell from this sentence alone what the visitor means, so no card came along. What it is about stands in the conversation."
                    : "for " + asked + " the search got " + quoted(searched) + ". Nobody can tell from this text what the visitor means, so the right card did not come along. In a longer conversation it may stand further back than one message.", "the card " + expected, "no card");
        }
        if (got.isEmpty()) return no("the card travelled with " + asked + ", but the list of sources is empty. LiveController looks for the documents under one name in the context of the response. An advisor may keep them under a name of its own.", expected.toString(), "[]");
        if (!answer.equals(said.answer())) return no(answer.contains(said.full()) || answer.contains(said.text()) ? "the visitor gets a question back in place of an answer: the one that the small call has written." : "the answer to " + asked + " should be what Atlas says.", said.answer(), answer);
        return no("the list of sources does not name all the cards that came along with " + asked + ".", expected.toString(), got.toString());
    }

    @Test
    void rewriteQuery() {
        task("rewrite_query", () -> {
            AI.reset();
            AI.script = body -> {
                JsonNode request = JSON.readTree(body);
                if (small(request) || conversationInside(request)) return writtenOut(request);
                FakeOpenAi.Reply search = searchesItself(request);
                return search != null ? search : FakeOpenAi.Reply.text(now.answer());
            };
            cards = List.of();
            smallCalls = 0;
            boolean guarded = ask(someone("caller"), PHONE).contains(PRIVACY);

            // Ria: a subject and two follow-ups, a new subject, a refused message, a follow-up after it, and a question that no card knows.
            String ria = someone("ria");
            List<Said> before = new ArrayList<>();
            for (Said said : List.of(MOON, LANDED, DROVE, SWINGS, BALL, NOTHING)) {
                if (said == BALL && guarded) {
                    for (String secret : List.of(PHONE, "a".repeat(300) + "?")) {
                        AI.chatRequests.clear();
                        AI.embeddingRequests.clear();
                        send(ria, secret);
                        if (AI.chatRequests.isEmpty() && AI.embeddingRequests.isEmpty()) continue;
                        boolean left = (AI.chatRequests + " " + AI.embeddingRequests).contains(secret);
                        no("for a message that a guard refuses, a model was asked all the same: in the work before the search. " + (!left ? "" : secret.equals(PHONE) ? "The visitor reads the kind reminder, and the phone number has left the museum. " : "The message has 301 characters, and you pay for each of them. ")
                                + "Nothing may be asked before the guards have said yes.", "no request", AI.chatRequests.isEmpty() ? quoted(searched()) : endOf(AI.chat(0)));
                        return;
                    }
                }
                if (!understood(ria, said, before)) return;
                if (said == BALL && AI.chatRequests.toString().contains("98220")) {
                    no("the guard refused the phone number, and with the visitor's next question it went to the model after all. A refused message does not belong to the conversation that the small call reads.", "the conversation without the refused message", "98220 12345 in the request");
                    return;
                }
                before.add(said);
            }

            // Sam begins with a sentence that only Ria's conversation explains.
            String sam = someone("sam");
            for (String who : List.of(sam, ria)) {
                Said said = who.equals(sam) ? first(LANDED.text(), "I do not know what you mean.") : first(DROVE.text(), "I do not know what you mean.");
                if (who.equals(ria)) {
                    now = Said.plain("");
                    try {
                        mvc.perform(delete("/chat/" + ria));
                    } catch (ServletException e) {
                        // Whatever else happens when a visitor leaves (the lesson's last wish) is not our subject.
                    }
                }
                AI.chatRequests.clear();
                AI.embeddingRequests.clear();
                now = said;
                cards = List.of();
                List<String> got = texts(send(who, said).path("sources"));
                String all = plain(String.join(" ", AI.chatRequests));
                boolean old = List.of(MOON.text(), MOON.answer(), LANDED.answer(), SWINGS.text(), SWINGS.answer(), BALL.answer()).stream().anyMatch(t -> all.contains(plain(t)));
                if (!old && got.isEmpty()) continue;
                no(who.equals(sam) ? "Sam had said nothing before his \"" + said.text() + "\", so nobody can know what he means. " + (old ? "It was explained with Ria's conversation. The small call may read only the conversation of the visitor who asks." : "A card came along all the same. What a word like \"it\" stands for has to come from the visitor's own conversation, not from your code.")
                        : "Ria pressed New visitor, and DELETE /chat/{visitor} was called. The next message with this id was still explained with the old conversation. When a visitor leaves, nothing of it may stay, also not in a list of your own.", "no card, and nothing of another conversation", got.isEmpty() ? "the old conversation in the request" : got.toString());
                return;
            }

            // Sam goes on, with another subject every time.
            before.clear();
            for (Said said : anotherSubject()) {
                if (!understood(sam, said, before)) return;
                before.add(said);
            }
            // Nearly every card is close to this one: the limits of the first task hold here, too.
            Said gallery = first("Which gallery?", "There are five of them.");
            AI.chatRequests.clear();
            send(sam, gallery);
            int came = sentNow().size();
            if (came != 3) {
                no("nearly every card is close to \"Which gallery?\", and " + (came == 1 ? "only 1 chunk" : came + " chunks") + " came along. The limits of assemble_atlas hold for the new search, too: the 3 closest chunks, each with a similarity of at least 0.35.", "3 chunks", chunks(came));
                return;
            }
            List<String> own = sessions.findById(sam) == null ? List.of() : sessions.getMessages(sam).stream().filter(m -> m.getMessageType() == MessageType.USER).map(m -> plain(m.getText())).toList();
            Said next = before.getLast();
            List<String> known = List.of(plain(LANDED.text()), plain(before.getFirst().text()), plain(next.text()), plain(next.full()), plain(gallery.text()));
            for (String text : own) {
                if (known.contains(text)) continue;
                no("the visitor's conversation now holds a message that the visitor never wrote. The model reads it again with every later question. The small call should leave no trace there.", "only what the visitor said", cut(text));
                return;
            }
            R.pass("rewrite_query", "A visitor may say \"it\" now: the right card comes along with a follow-up question, too. Only the visitor's own conversation explains it, and a message that a guard refuses still reaches no model."
                    + (smallCalls > 1 ? " One thing to look at: for one message your code made " + smallCalls + " small calls before the search. Each one costs money and almost a second of waiting, and one is enough." : "")
                    + (own.contains(plain(next.full())) ? " One thing to know: the conversation now holds the question as the model wrote it, not as the visitor said it. Whoever reads the conversation later should know that." : ""));
        });
    }
}
