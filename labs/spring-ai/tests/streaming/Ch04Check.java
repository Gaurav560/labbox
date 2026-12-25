package com.atlas.check;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 4: streaming, read over a real HTTP connection, piece by piece. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch04Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final String QUESTION = "When is the show?";
    static final String ANSWER = "The planetarium show starts at four o'clock.";
    static final List<String> PIECES = FakeOpenAi.pieces(ANSWER);

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("spring.ai.openai.base-url", AI::baseUrl);
        r.add("spring.ai.openai.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() {
        AI.stop();
    }

    @LocalServerPort
    int port;

    /** What the visitor got. live: the first piece was here before the model had written the last one. broken: it ended with an error. */
    record Got(int status, String type, String body, boolean live, boolean broken) {}

    /** Asks; when the first piece came too late, once more: on a very busy computer eight seconds can pass for another reason. */
    Got ask(String path) throws Exception {
        AI.reset();
        AI.script = b -> FakeOpenAi.Reply.text(ANSWER);
        Got got = once(path);
        if (got.live()) return got;
        AI.reset();
        AI.script = b -> FakeOpenAi.Reply.text(ANSWER);
        return once(path);
    }

    /** Asks like curl -N. The model stops in the middle of its answer until the first piece has arrived here (or 8 seconds have passed). */
    Got once(String path) throws Exception {
        CountDownLatch first = new CountDownLatch(1);
        AtomicBoolean live = new AtomicBoolean(true);
        AI.halfway = () -> {
            try { live.set(first.await(8, TimeUnit.SECONDS)); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        };
        HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path)).timeout(Duration.ofSeconds(60)).build();
        HttpResponse<InputStream> r = HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofInputStream());
        StringBuilder body = new StringBuilder();
        boolean broken = false;
        try (InputStreamReader in = new InputStreamReader(r.body(), StandardCharsets.UTF_8)) {
            char[] part = new char[1024];
            for (int n; (n = in.read(part)) >= 0; ) {
                body.append(part, 0, n);
                if (body.indexOf(PIECES.get(0)) >= 0) first.countDown();
            }
        } catch (IOException e) {
            broken = true;
        }
        return new Got(r.statusCode(), r.headers().firstValue("Content-Type").orElse(""), body.toString().replace("\r", ""), live.get(), broken);
    }

    /** One server-sent event. A part that was not sent is null. */
    record Event(String name, String data) {}

    /** Reads the events of a stream as a browser does: blocks of lines, an empty line after each; one space after the colon belongs to the format. */
    static List<Event> events(String body) {
        List<Event> all = new ArrayList<>();
        for (String block : body.split("\n\n")) {
            String name = null, data = null;
            for (String line : block.split("\n")) {
                if (line.startsWith("event:")) name = line.substring(6).strip();
                if (line.startsWith("data:")) data = (data == null ? "" : data + "\n") + line.substring(line.startsWith("data: ") ? 6 : 5);
            }
            if (name != null || data != null) all.add(new Event(name, data));
        }
        return all;
    }

    /** What both tasks need: one streamed request with the visitor's question, and an answer without an error. Returns false after a failure. */
    boolean asked(String task, String path, Got got) {
        String start = got.body().length() > 200 ? got.body().substring(0, 200) : got.body();
        if (AI.chatRequests.isEmpty()) {
            R.fail(task, "GET " + path + " never called the model" + (got.status() == 200 ? "" : ": it ended with an error (status " + got.status() + ")") + ".", "the answer, piece by piece", start);
            return false;
        }
        for (int i = 0; i < AI.chatRequests.size(); i++) {
            if (AI.chat(i).path("stream").asBoolean(false)) continue;
            R.fail(task, "the model was asked for the whole answer at once, and the visitor waits until it is complete. That is what .call() does: here, use the way that hands over the pieces.");
            return false;
        }
        List<String> users = FakeOpenAi.texts(AI.chat(-1), "user");
        if (users.isEmpty() || !users.get(users.size() - 1).equals(QUESTION)) {
            R.fail(task, "the model was asked something else than the visitor's question, the parameter q.", QUESTION, String.join(" / ", users));
            return false;
        }
        if (AI.chatRequests.size() > 1) {
            R.fail(task, "the model was asked " + AI.chatRequests.size() + " times for one question. Every request costs money, and each answer has other words: use the pieces of one stream.", "1 request", AI.chatRequests.size() + " requests");
            return false;
        }
        if (got.broken() || got.status() != 200) {
            R.fail(task, "an error in your code ended the answer early. Ask the same with curl: the app's log in Terminal 1 then shows the error. (A null in map(...) is a usual reason.)", ANSWER, start);
            return false;
        }
        return true;
    }

    /** Were the pieces handed over while the model was still writing? */
    static final String LATE = "the pieces came all together, after the model had finished. Something in your code waits for the whole answer first (collectList() and block() do that). Give the Flux itself back: Spring sends each piece as it comes.";

    @Test
    void streamAnswer() {
        R.task("stream_answer", () -> {
            Got got = ask("/stream?q=When%20is%20the%20show%3F");
            if (!asked("stream_answer", "/stream", got)) return;
            if (!got.type().startsWith("text/event-stream")) {
                R.fail("stream_answer", "the answer is not an event stream any more. Keep produces = MediaType.TEXT_EVENT_STREAM_VALUE in the method's @GetMapping.", "text/event-stream", got.type());
                return;
            }
            List<String> pieces = events(got.body()).stream().map(Event::data).filter(d -> d != null && !d.isEmpty()).toList();
            if (!pieces.equals(PIECES)) {
                String text = String.join("", pieces);
                if (text.equals(ANSWER)) R.fail("stream_answer", "the text is complete, but not in the pieces of the model: send each one on its own, exactly as it comes.", PIECES.size() + " pieces", pieces.size() + (pieces.size() == 1 ? " piece" : " pieces"));
                else if (text.replace(" ", "").equals(ANSWER.replace(" ", ""))) R.fail("stream_answer", "the spaces are not the model's. A piece brings its own space along, or none, so send each one unchanged: a page joins them just as they come.", ANSWER, text);
                else R.fail("stream_answer", "/stream should send the model's pieces, all of them and nothing else.", ANSWER, text);
                return;
            }
            if (!got.live()) { R.fail("stream_answer", LATE); return; }
            R.pass("stream_answer", "The answer arrived in " + pieces.size() + " pieces, and the first one was here while the model was still writing.");
        });
    }

    @Test
    void streamEvents() {
        R.task("stream_events", () -> {
            Got got = ask("/stream/events?q=When%20is%20the%20show%3F");
            if (!asked("stream_events", "/stream/events", got)) return;
            List<Event> events = events(got.body());
            List<Event> tokens = events.stream().filter(e -> "token".equals(e.name())).toList();
            long done = events.stream().filter(e -> "done".equals(e.name())).count();
            if (tokens.isEmpty()) {
                R.fail("stream_events", "no event has the name token. Every piece of the answer should be an event with that name: the text goes into builder(...), the name into event(...).", "event:token for each piece", got.body().length() > 200 ? got.body().substring(0, 200) : got.body());
                return;
            }
            if (done > 1) {
                R.fail("stream_events", "done came " + done + " times, so the page thinks again and again that the answer is finished. Send it once, behind the whole stream, not in the step that changes the pieces.", "one done event, the last one", done + " done events");
                return;
            }
            Event last = events.get(events.size() - 1);
            if (done == 0 || !"done".equals(last.name())) {
                R.fail("stream_events", done == 0
                        ? "no event named done came. After the last piece, send one more event with this name, so the page knows that the answer is complete. (concatWith gives back a new Flux: return that one.)"
                        : "done came before the last piece, so the page hangs up too early. It belongs behind the whole stream: concatWith waits for the end of the first Flux.",
                        "event:done at the end", "the last event is " + (last.name() == null ? "without a name" : last.name()));
                return;
            }
            if (last.data() == null) {
                R.fail("stream_events", "your done event has no data: line, and a browser throws such an event away, so the page never hears it. Give it an empty text as its data.", "event:done and a data: line", "event:done alone");
                return;
            }
            if (!last.data().isEmpty()) {
                R.fail("stream_events", "your done event carries a text. It only says that the answer is complete, so its data should be an empty text.", "\"\"", "\"" + last.data() + "\"");
                return;
            }
            List<String> pieces = tokens.stream().map(e -> e.data() == null ? "" : e.data()).filter(d -> !d.isEmpty()).toList();
            if (!pieces.equals(PIECES)) {
                String text = String.join("", pieces);
                if (text.equals(ANSWER)) R.fail("stream_events", "the text is complete, but not in the pieces of the model: every piece should be an event of its own.", PIECES.size() + " token events", pieces.size() + (pieces.size() == 1 ? " token event" : " token events"));
                else if (text.replace(" ", "").equals(ANSWER.replace(" ", ""))) R.fail("stream_events", "the spaces are not the model's. A piece brings its own space along, or none: put it into the event unchanged.", ANSWER, text);
                else R.fail("stream_events", "the data of the token events together should be the model's answer.", ANSWER, text);
                return;
            }
            if (!got.live()) { R.fail("stream_events", LATE); return; }
            R.pass("stream_events", pieces.size() + " token events, then done: a page can show the answer as it grows and know when it is finished.");
        });
    }
}
