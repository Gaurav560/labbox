package com.atlas.check;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Function;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** A fake OpenAI-compatible server for checks: records every request, answers from a script. No network, no model. */
public final class FakeOpenAi {
    /** What the fake model says: plain text, or a request to call one tool with JSON arguments. */
    public record Reply(String text, String toolName, String toolArgs) {
        public static Reply text(String text) { return new Reply(text, null, null); }
        public static Reply tool(String name, String args) { return new Reply(null, name, args); }
    }

    public final List<String> chatRequests = new CopyOnWriteArrayList<>();
    public final List<String> embeddingRequests = new CopyOnWriteArrayList<>();
    public volatile Function<String, Reply> script = body -> Reply.text("Hello from the fake model.");
    /** Called once in every streamed answer, when half of its pieces are out and the rest is not written yet. */
    public volatile Runnable halfway = () -> { };
    private final HttpServer server;

    public FakeOpenAi() {
        try {
            server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        server.createContext("/", this::handle);
        server.setExecutor(java.util.concurrent.Executors.newCachedThreadPool());
        server.start();
    }


    private static final JsonMapper JSON = JsonMapper.builder().build();

    /** Forget every recorded request (each check starts clean). */
    public void reset() {
        chatRequests.clear();
        embeddingRequests.clear();
        script = body -> Reply.text("Hello from the fake model.");
        halfway = () -> { };
    }

    /** The pieces in which a streamed answer is sent: words with their own space in front, as a real model sends them. */
    public static List<String> pieces(String text) { return List.of(text.split("(?= )")); }

    /** The i-th chat request as JSON (negative counts from the end: -1 is the last). */
    public JsonNode chat(int i) {
        int n = chatRequests.size();
        if (n == 0) throw new IllegalStateException("the app never called the model");
        return JSON.readTree(chatRequests.get(i < 0 ? n + i : i));
    }

    /** The text of every message with this role in a request, in order. */
    public static List<String> texts(JsonNode request, String role) {
        List<String> out = new java.util.ArrayList<>();
        for (JsonNode m : request.path("messages")) {
            if (role.equals(m.path("role").asString())) out.add(m.path("content").asString(""));
        }
        return out;
    }

    /** The names of the tools a request offered the model. */
    public static List<String> tools(JsonNode request) {
        List<String> out = new java.util.ArrayList<>();
        for (JsonNode t : request.path("tools")) out.add(t.path("function").path("name").asString());
        return out;
    }

    public String baseUrl() { return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1"; }
    public void stop() { server.stop(0); }
    public String lastChat() { return chatRequests.isEmpty() ? "" : chatRequests.get(chatRequests.size() - 1); }

    private void handle(HttpExchange ex) throws IOException {
        String body = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
        String path = ex.getRequestURI().getPath();
        if (path.endsWith("/embeddings")) {
            embeddingRequests.add(body);
            send(ex, 200, "application/json", embeddings(body));
            return;
        }
        if (!path.endsWith("/chat/completions")) {
            send(ex, 404, "application/json", "{\"error\":{\"message\":\"no such path " + esc(path) + "\"}}");
            return;
        }
        chatRequests.add(body);
        Reply r = script.apply(body);
        boolean stream = body.replace(" ", "").contains("\"stream\":true");
        if (stream) {
            ex.getResponseHeaders().add("Content-Type", "text/event-stream");
            ex.sendResponseHeaders(200, 0);
            // The same chunks as the LabBox gateway sends: a first one with an empty text, the pieces, the end, and a last one with the tokens and no text at all.
            String chunk = "data: {\"id\":\"c1\",\"object\":\"chat.completion.chunk\",\"created\":1,\"model\":\"ai-chat\",\"choices\":[%s]%s}\n\n";
            try (OutputStream out = ex.getResponseBody()) {
                write(out, chunk.formatted("{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"\"},\"finish_reason\":null}", ""));
                List<String> pieces = pieces(r.text());
                for (int i = 0; i < pieces.size(); i++) {
                    if (i == (pieces.size() + 1) / 2) halfway.run();
                    write(out, chunk.formatted("{\"index\":0,\"delta\":{\"content\":\"" + esc(pieces.get(i)) + "\"},\"finish_reason\":null}", ""));
                }
                write(out, chunk.formatted("{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}", ""));
                write(out, chunk.formatted("", ",\"usage\":{\"prompt_tokens\":42,\"completion_tokens\":8,\"total_tokens\":50}") + "data: [DONE]\n\n");
            }
            return;
        }
        String message = r.toolName() == null
                ? "{\"role\":\"assistant\",\"content\":\"" + esc(r.text()) + "\"}"
                : "{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{\"id\":\"call_1\",\"type\":\"function\",\"function\":{\"name\":\"" + r.toolName() + "\",\"arguments\":\"" + esc(r.toolArgs()) + "\"}}]}";
        String finish = r.toolName() == null ? "stop" : "tool_calls";
        send(ex, 200, "application/json", "{\"id\":\"c1\",\"object\":\"chat.completion\",\"created\":1,\"model\":\"ai-chat\",\"choices\":[{\"index\":0,\"message\":" + message
                + ",\"finish_reason\":\"" + finish + "\"}],\"usage\":{\"prompt_tokens\":42,\"completion_tokens\":8,\"total_tokens\":50}}");
    }

    private static void write(OutputStream out, String text) throws IOException {
        out.write(text.getBytes(StandardCharsets.UTF_8));
        out.flush();
    }

    /** A tiny, predictable embedding: one number for each of a few keywords, and a last one for "none of them". Similar texts get similar vectors. */
    static final String[] WORDS = {"pendulum", "planetarium", "show", "gallery", "dinosaur", "robot", "ticket", "hours"};
    /** The keywords of this server. A check may add its own, before the app starts and embeds its cards. */
    public volatile String[] words = WORDS;
    /** Pieces of sentences that stand on no card. A text with nothing else is close to no card; beside a keyword they count little. */
    public volatile String[] asides = {};

    private String embeddings(String body) {
        String[] words = this.words, asides = this.asides;
        JsonNode input = JSON.readTree(body).path("input");
        List<String> inputs = new java.util.ArrayList<>();
        if (input.isArray()) for (JsonNode one : input) inputs.add(one.asString(""));
        else inputs.add(input.asString(""));
        StringBuilder data = new StringBuilder();
        for (int i = 0; i < inputs.size(); i++) {
            String t = inputs.get(i).toLowerCase();
            double[] v = new double[words.length + 1 + asides.length];
            v[words.length] = 1;
            for (int k = 0; k < words.length; k++) {
                boolean has = t.contains(words[k]);
                v[k] = has ? 1 : 0.01;
                if (has) v[words.length] = 0.01;
            }
            for (int k = 0; k < asides.length; k++) {
                if (!t.contains(asides[k])) continue;
                v[words.length + 1 + k] = 0.4;
                v[words.length] = 0.01;
            }
            double norm = 0;
            for (double x : v) norm += x * x;
            StringBuilder vec = new StringBuilder();
            for (int k = 0; k < v.length; k++) vec.append(k == 0 ? "" : ",").append(v[k] / Math.sqrt(norm));
            data.append(i == 0 ? "" : ",").append("{\"object\":\"embedding\",\"index\":").append(i).append(",\"embedding\":[").append(vec).append("]}");
        }
        return "{\"object\":\"list\",\"data\":[" + data + "],\"model\":\"ai-embed\",\"usage\":{\"prompt_tokens\":3,\"total_tokens\":3}}";
    }

    private static void send(HttpExchange ex, int code, String type, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", type);
        ex.sendResponseHeaders(code, bytes.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    static String esc(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n");
    }
}
