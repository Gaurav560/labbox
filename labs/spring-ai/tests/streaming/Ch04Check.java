package com.atlas.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 4: streaming, read over a real HTTP connection. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch04Check {
    static final FakeOpenAi AI = new FakeOpenAi();
    static final String ANSWER = "The planetarium show starts at four o'clock.";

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

    String stream(String path) throws Exception {
        HttpRequest req = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                .header("Accept", "text/event-stream").timeout(Duration.ofSeconds(20)).build();
        return HttpClient.newHttpClient().send(req, HttpResponse.BodyHandlers.ofString()).body();
    }

    /** Joins the data lines of an event stream back into text. */
    static String data(String body) {
        StringBuilder b = new StringBuilder();
        for (String line : body.split("\n")) {
            if (line.startsWith("data:")) b.append(line.substring(5));
        }
        return b.toString();
    }

    /** One server-sent event. A part that was not sent is null. */
    record Event(String name, String data) {}

    /** Reads the events of a stream: blocks of lines, with an empty line after each block. */
    static List<Event> events(String body) {
        List<Event> all = new ArrayList<>();
        for (String block : body.replace("\r", "").split("\n\n")) {
            String name = null, data = null;
            for (String line : block.split("\n")) {
                if (line.startsWith("event:")) name = line.substring(6).strip();
                if (line.startsWith("data:")) data = (data == null ? "" : data) + line.substring(5);
            }
            if (name != null || data != null) all.add(new Event(name, data));
        }
        return all;
    }

    @Test
    void streamAnswer() {
        R.task("stream_answer", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(ANSWER);
            String body = stream("/stream?q=When%20is%20the%20show%3F");
            if (AI.chatRequests.isEmpty()) {
                R.fail("stream_answer", "GET /stream never called the model.", "the answer, piece by piece", body);
                return;
            }
            if (!AI.chat(-1).path("stream").asBoolean(false)) {
                R.fail("stream_answer", "the model was asked for the whole answer at once. Use .stream().content() instead of .call().content().");
                return;
            }
            String text = data(body);
            if (!text.replace(" ", "").equals(ANSWER.replace(" ", "")) || body.split("data:").length < 4) {
                R.fail("stream_answer", "/stream should send the model's pieces as they arrive, as server-sent events.", ANSWER, text);
                return;
            }
            R.pass("stream_answer", "The answer arrived in " + (body.split("data:").length - 1) + " pieces, each sent the moment the model wrote it.");
        });
    }

    @Test
    void streamEvents() {
        R.task("stream_events", () -> {
            AI.reset();
            AI.script = b -> FakeOpenAi.Reply.text(ANSWER);
            String body = stream("/stream/events?q=When%20is%20the%20show%3F");
            if (AI.chatRequests.isEmpty() || !AI.chat(-1).path("stream").asBoolean(false)) {
                R.fail("stream_events", "GET /stream/events should stream the model's answer, like /stream.", "events named token, then done", body.length() > 200 ? body.substring(0, 200) : body);
                return;
            }
            List<Event> events = events(body);
            List<Event> pieces = events.stream().filter(e -> "token".equals(e.name())).toList();
            long done = events.stream().filter(e -> "done".equals(e.name())).count();
            if (pieces.size() < 3) {
                R.fail("stream_events", "each piece of the answer should be an event named token: ServerSentEvent.builder(piece).event(\"token\").build().", "event:token for each piece", body.length() > 200 ? body.substring(0, 200) : body);
                return;
            }
            if (done > 1) {
                R.fail("stream_events", "done came " + done + " times, once after every piece, so the page thinks the answer is finished again and again. Send it once, after the whole stream: concatWith(...) adds it at the end, outside of map.", "one done event, the last one", done + " done events");
                return;
            }
            Event last = events.get(events.size() - 1);
            if (done == 0 || !"done".equals(last.name())) {
                R.fail("stream_events", "after the last piece, send one more event named done, so the page knows the answer is complete. Flux has concatWith(...).", "event:done at the end", "the last event is " + (last.name() == null ? "without a name" : last.name()));
                return;
            }
            if (last.data() == null) {
                R.fail("stream_events", "your done event has no data: line, and a browser throws such an event away, so the page never hears it. Build it with an empty text: ServerSentEvent.builder(\"\").", "event:done and a data: line", "event:done alone");
                return;
            }
            String text = String.join("", pieces.stream().map(Event::data).toList());
            if (!text.replace(" ", "").equals(ANSWER.replace(" ", ""))) {
                R.fail("stream_events", "the token events together should be the model's whole answer, unchanged.", ANSWER, text);
                return;
            }
            R.pass("stream_events", pieces.size() + " token events, then done: a page can show the answer as it grows and know when it is finished.");
        });
    }
}
