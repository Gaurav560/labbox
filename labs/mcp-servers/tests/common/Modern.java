package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * A small 2026-07-28 (modern) MCP client for checks, over plain HTTP: no session, every request carries its protocol
 * version and client details in _meta and the Mcp-Method, MCP-Protocol-Version and (where needed) Mcp-Name headers.
 */
public final class Modern {

    public static final String VERSION = "2026-07-28";
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    /** One HTTP exchange: the status, every JSON-RPC message in the body (notifications first), and the last one. */
    public record Reply(int status, List<JsonNode> messages, Map<String, List<String>> headers) {
        public JsonNode last() {
            return messages.isEmpty() ? JSON.createObjectNode() : messages.get(messages.size() - 1);
        }

        public JsonNode result() {
            return last().path("result");
        }

        public JsonNode error() {
            return last().path("error");
        }

        public List<JsonNode> notifications(String method) {
            return messages.stream().filter(m -> method.equals(m.path("method").asString(""))).toList();
        }
    }

    final String url;
    public Map<String, Object> capabilities = Map.of();
    public final Map<String, String> extraHeaders = new LinkedHashMap<>();

    public Modern(int port) {
        this.url = "http://127.0.0.1:" + port + "/mcp";
    }

    /** A request with the given params; name is the Mcp-Name header (tool, prompt or resource URI), or null. */
    public Reply call(String method, Map<String, Object> params, String name) throws Exception {
        var p = new LinkedHashMap<String, Object>(params);
        @SuppressWarnings("unchecked")
        var meta = new LinkedHashMap<String, Object>((Map<String, Object>) p.getOrDefault("_meta", Map.of()));
        meta.put("io.modelcontextprotocol/protocolVersion", VERSION);
        meta.put("io.modelcontextprotocol/clientInfo", Map.of("name", "check", "version", "1"));
        meta.put("io.modelcontextprotocol/clientCapabilities", capabilities);
        p.put("_meta", meta);
        String body = JSON.writeValueAsString(Map.of("jsonrpc", "2.0", "id", 1, "method", method, "params", p));
        var b = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(20))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream")
                .header("MCP-Protocol-Version", VERSION).header("Mcp-Method", method);
        if (name != null) b.header("Mcp-Name", name);
        extraHeaders.forEach(b::header);
        return send(b.POST(HttpRequest.BodyPublishers.ofString(body)).build());
    }

    public Reply call(String method) throws Exception {
        return call(method, Map.of(), null);
    }

    /** tools/call for one tool. */
    public Reply tool(String tool, Map<String, Object> arguments) throws Exception {
        return call("tools/call", Map.of("name", tool, "arguments", arguments), tool);
    }

    /** A raw POST, for requests a modern server should refuse. */
    public Reply raw(String body, Map<String, String> headers) throws Exception {
        var b = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(20))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream");
        headers.forEach(b::header);
        return send(b.POST(HttpRequest.BodyPublishers.ofString(body)).build());
    }

    static Reply send(HttpRequest req) throws Exception {
        var resp = HTTP.send(req, HttpResponse.BodyHandlers.ofString());
        var out = new ArrayList<JsonNode>();
        String body = resp.body() == null ? "" : resp.body().strip();
        if (body.startsWith("{")) {
            out.add(JSON.readTree(body));
        } else {
            for (String line : body.split("\n")) {
                if (line.startsWith("data:")) {
                    String data = line.substring(5).strip();
                    if (data.startsWith("{")) out.add(JSON.readTree(data));
                }
            }
        }
        return new Reply(resp.statusCode(), out, resp.headers().map());
    }

    /** The text items of a tool result, joined. */
    public static String text(JsonNode result) {
        var sb = new StringBuilder();
        for (JsonNode c : result.path("content")) sb.append(c.path("text").asString(""));
        return sb.toString();
    }
}
