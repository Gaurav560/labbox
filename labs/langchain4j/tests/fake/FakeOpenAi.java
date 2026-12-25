package com.setu.check;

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

/** A fake OpenAI-compatible server for checks: records every request (and its key), answers from a script. No network, no model. */
public final class FakeOpenAi {
    /** What the fake model says: plain text, a request to call one tool with JSON arguments, or an HTTP error. */
    public record Reply(String text, String toolName, String toolArgs, int status) {
        public static Reply text(String text) { return new Reply(text, null, null, 200); }
        public static Reply tool(String name, String args) { return new Reply(null, name, args, 200); }
        public static Reply error(int status, String message) { return new Reply(message, null, null, status); }
    }

    public final List<String> chatRequests = new CopyOnWriteArrayList<>();
    public final List<String> embeddingRequests = new CopyOnWriteArrayList<>();
    /** The Authorization and Content-Type headers of every request, in order. */
    public final List<String> authorizations = new CopyOnWriteArrayList<>();
    public final List<String> contentTypes = new CopyOnWriteArrayList<>();
    /** Requests to a path that this server does not have, for example /v1/chat/completions/chat/completions. */
    public final List<String> wrongPaths = new CopyOnWriteArrayList<>();
    /** The method of every request (GET, POST), and what it offered in an Upgrade header (h2c for HTTP/2), or null, in order. */
    public final List<String> methods = new CopyOnWriteArrayList<>();
    public final List<String> upgrades = new CopyOnWriteArrayList<>();
    public volatile Function<String, Reply> script = body -> Reply.text("Hello from the fake model.");
    /** The token counts that every answer reports. */
    public volatile int tokensIn = 42, tokensOut = 8;
    /** A text with this word gets an embedding that no other text is near to; null for none. */
    public volatile String unrelated;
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
        authorizations.clear();
        contentTypes.clear();
        wrongPaths.clear();
        methods.clear();
        upgrades.clear();
        tokensIn = 42;
        tokensOut = 8;
        unrelated = null;
        script = body -> Reply.text("Hello from the fake model.");
    }

    /** The i-th chat request as JSON (negative counts from the end: -1 is the last). */
    public JsonNode chat(int i) {
        int n = chatRequests.size();
        if (n == 0) throw new IllegalStateException("your code never called the model: no request arrived.");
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

    private static final java.util.regex.Pattern REWRITE = java.util.regex.Pattern.compile("retrie(?:ve|val).*User query: ([^\\n]+)", java.util.regex.Pattern.DOTALL);

    /** The question that one of LangChain4j's query transformers asks the model to write out for the search ("Go deeper" of chapters 23 and 30), or null for every other request. */
    public static String toRewrite(JsonNode request) {
        List<String> users = texts(request, "user");
        var m = REWRITE.matcher(users.isEmpty() ? "" : users.get(users.size() - 1));
        return m.find() ? m.group(1).strip() : null;
    }

    /** Every question gets this answer. A question to write out for the search comes back as it is. */
    public void answer(String text) {
        script = body -> {
            String question = toRewrite(JSON.readTree(body));
            return Reply.text(question == null ? text : question);
        };
    }

    /** How many requests asked for an answer, without those that only write a question out. */
    public long answers() {
        return chatRequests.stream().filter(r -> toRewrite(JSON.readTree(r)) == null).count();
    }

    /** True when a request begins with its system message. */
    public static boolean systemFirst(JsonNode request) {
        return "system".equals(request.path("messages").path(0).path("role").asString());
    }

    /** The names of the tools a request offered the model. */
    public static List<String> tools(JsonNode request) {
        List<String> out = new java.util.ArrayList<>();
        for (JsonNode t : request.path("tools")) out.add(t.path("function").path("name").asString());
        return out;
    }

    public String baseUrl() { return "http://127.0.0.1:" + server.getAddress().getPort() + "/v1"; }
    /** The address of the last request that went to a wrong path, or null. */
    public String wrongAddress() {
        return wrongPaths.isEmpty() ? null : "http://127.0.0.1:" + server.getAddress().getPort() + wrongPaths.get(wrongPaths.size() - 1);
    }
    public void stop() { server.stop(0); }
    public String lastChat() { return chatRequests.isEmpty() ? "" : chatRequests.get(chatRequests.size() - 1); }

    private void handle(HttpExchange ex) throws IOException {
        String body = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
        String path = ex.getRequestURI().getPath();
        methods.add(ex.getRequestMethod());
        upgrades.add(ex.getRequestHeaders().getFirst("Upgrade"));
        authorizations.add(String.valueOf(ex.getRequestHeaders().getFirst("Authorization")));
        contentTypes.add(String.valueOf(ex.getRequestHeaders().getFirst("Content-Type")));
        if (path.equals("/v1/embeddings")) {
            embeddingRequests.add(body);
            send(ex, 200, "application/json", embeddings(body));
            return;
        }
        if (!path.equals("/v1/chat/completions")) {
            wrongPaths.add(path);
            send(ex, 404, "application/json", "{\"error\":{\"message\":\"no such path " + esc(path) + "\"}}");
            return;
        }
        chatRequests.add(body);
        Reply r = script.apply(body);
        if (r.status() != 200) {
            send(ex, r.status(), "application/json", "{\"error\":{\"message\":\"" + esc(r.text()) + "\"}}");
            return;
        }
        boolean stream = body.replace(" ", "").contains("\"stream\":true");
        if (stream) {
            ex.getResponseHeaders().add("Content-Type", "text/event-stream");
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                String[] words = r.text().split("(?<= )");
                for (String w : words) {
                    out.write(("data: {\"id\":\"c1\",\"object\":\"chat.completion.chunk\",\"created\":1,\"model\":\"ai-chat\",\"choices\":[{\"index\":0,\"delta\":{\"content\":\"" + esc(w) + "\"},\"finish_reason\":null}]}\n\n").getBytes(StandardCharsets.UTF_8));
                    out.flush();
                }
                out.write("data: {\"id\":\"c1\",\"object\":\"chat.completion.chunk\",\"created\":1,\"model\":\"ai-chat\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n".getBytes(StandardCharsets.UTF_8));
            }
            return;
        }
        String message = r.toolName() == null
                ? "{\"role\":\"assistant\",\"content\":\"" + esc(r.text()) + "\"}"
                : "{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{\"id\":\"call_1\",\"type\":\"function\",\"function\":{\"name\":\"" + r.toolName() + "\",\"arguments\":\"" + esc(r.toolArgs()) + "\"}}]}";
        String finish = r.toolName() == null ? "stop" : "tool_calls";
        send(ex, 200, "application/json", "{\"id\":\"c1\",\"object\":\"chat.completion\",\"created\":1,\"model\":\"ai-chat\",\"choices\":[{\"index\":0,\"message\":" + message
                + ",\"finish_reason\":\"" + finish + "\"}],\"usage\":{\"prompt_tokens\":" + tokensIn + ",\"completion_tokens\":" + tokensOut + ",\"total_tokens\":" + (tokensIn + tokensOut) + "}}");
    }

    /** A tiny, predictable embedding: 8 numbers counting a few keywords, so similar texts get similar vectors. */
    static final String[] WORDS = {"refund", "luggage", "bicycle", "pet", "heavy rain", "wheelchair", "instrument", "landslide"};

    private String embeddings(String body) {
        JsonNode input = JSON.readTree(body).path("input");   // read as JSON: a learner's own text may have brackets and quotes in it
        List<String> inputs = new java.util.ArrayList<>();
        if (input.isArray()) for (JsonNode one : input) inputs.add(one.asString(""));
        else inputs.add(input.asString(""));
        StringBuilder data = new StringBuilder();
        for (int i = 0; i < inputs.size(); i++) {
            String t = inputs.get(i).toLowerCase();
            double[] v = new double[WORDS.length];
            double norm = 0;
            for (int k = 0; k < WORDS.length; k++) {
                v[k] = unrelated != null && t.contains(unrelated) ? -1 : t.contains(WORDS[k]) ? 1 : 0.01;
                norm += v[k] * v[k];
            }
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
