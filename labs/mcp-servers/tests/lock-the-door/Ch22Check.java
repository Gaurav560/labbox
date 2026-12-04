package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 8: who may knock, and who may come in. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch22Check {

    static final int PORT = Ports.free();
    static final String KEY = System.getenv().getOrDefault("OPSDESK_API_KEY", "");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    static final String DISCOVER = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"server/discover\",\"params\":{\"_meta\":{"
            + "\"io.modelcontextprotocol/protocolVersion\":\"2026-07-28\",\"io.modelcontextprotocol/clientInfo\":{\"name\":\"check\",\"version\":\"1\"},"
            + "\"io.modelcontextprotocol/clientCapabilities\":{}}}}";

    static final HttpClient HTTP = HttpClient.newBuilder().build();

    /** POST server/discover with these extra headers; returns the status code. */
    static HttpResponse<String> discover(Map<String, String> headers) throws Exception {
        var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/mcp"))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream")
                .header("MCP-Protocol-Version", "2026-07-28").header("Mcp-Method", "server/discover");
        headers.forEach(b::header);
        return HTTP.send(b.POST(HttpRequest.BodyPublishers.ofString(DISCOVER)).build(), HttpResponse.BodyHandlers.ofString());
    }

    static HttpResponse<String> get(String path, String auth) throws Exception {
        var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + path)).GET();
        if (auth != null) b.header("Authorization", auth);
        return HTTP.send(b.build(), HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void originCheck() {
        R.task("origin_check", () -> {
            var auth = Map.of("Authorization", "Bearer " + KEY);
            int plain = discover(auth).statusCode();
            var dashboard = discover(Map.of("Authorization", "Bearer " + KEY, "Origin", "https://ops.kaveri.cloud"));
            var evil = discover(Map.of("Authorization", "Bearer " + KEY, "Origin", "http://evil.example"));
            if (plain != 200) {
                R.fail("origin_check", "a request with no Origin from an allowed host should work.", "200", plain + "");
                return;
            }
            if (dashboard.statusCode() != 200) {
                R.fail("origin_check", "the operations dashboard (Origin https://ops.kaveri.cloud) is refused. Add a ServerHttpHeaderValidator bean "
                        + "built with DefaultServerTransportSecurityValidator.builder().allowedOrigins(allowedOrigins).", "200", dashboard.statusCode() + " " + dashboard.body());
                return;
            }
            if (evil.statusCode() != 403) {
                R.fail("origin_check", "a page on http://evil.example must be refused (403): allow only the configured origins.", "403", evil.statusCode() + "");
                return;
            }
            // HttpClient will not send a Host header of our choosing, so the Host test goes through a raw socket.
            try (var s = new java.net.Socket("127.0.0.1", PORT)) {
                String req = "POST /mcp HTTP/1.1\r\nHost: evil.example:" + PORT + "\r\nContent-Type: application/json\r\n"
                        + "Accept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2026-07-28\r\nMcp-Method: server/discover\r\n"
                        + "Authorization: Bearer " + KEY + "\r\nContent-Length: " + DISCOVER.getBytes().length + "\r\nConnection: close\r\n\r\n" + DISCOVER;
                s.getOutputStream().write(req.getBytes());
                String status = new String(s.getInputStream().readNBytes(12));
                if (!status.contains("421")) {
                    R.fail("origin_check", "a request addressed to evil.example (the DNS rebinding trick) must be refused (421): pass allowedHosts too.",
                            "HTTP/1.1 421", status);
                    return;
                }
            }
            R.pass("origin_check", "The dashboard's origin gets in, http://evil.example gets 403, and a request for the host evil.example gets 421.");
        });
    }

    @Test
    void apiKey() {
        R.task("api_key", () -> {
            String props = Files.readString(Path.of("src/main/resources/application.properties"));
            var line = props.lines().filter(l -> l.startsWith("opsdesk.api-key")).findFirst().orElse("");
            if (!line.contains("${")) {
                R.fail("api_key", "the API key must come from the environment: opsdesk.api-key=${OPSDESK_API_KEY}.", "${OPSDESK_API_KEY}", line);
                return;
            }
            var none = discover(Map.of());
            if (none.statusCode() != 401 || none.headers().firstValue("WWW-Authenticate").isEmpty()) {
                R.fail("api_key", "a request with no key should get 401 with a WWW-Authenticate header, before MCP sees it.",
                        "401, WWW-Authenticate: Bearer ...", none.statusCode() + " " + none.headers().firstValue("WWW-Authenticate").orElse("(no header)"));
                return;
            }
            var wrong = discover(Map.of("Authorization", "Bearer " + KEY + "x"));
            var right = discover(Map.of("Authorization", "Bearer " + KEY));
            if (wrong.statusCode() != 401 || right.statusCode() != 200) {
                R.fail("api_key", "a wrong key must get 401 and the right one 200.", "401 then 200", wrong.statusCode() + " then " + right.statusCode());
                return;
            }
            int other = get("/status", null).statusCode();
            int approvals = get("/approvals/APR-0", null).statusCode();
            if (other != 401) {
                R.fail("api_key", "deny by default: every path needs the key, not only /mcp, so a page added later is locked from its first day.",
                        "GET /status without a key: 401", "GET /status without a key: " + other);
                return;
            }
            if (approvals == 401) {
                R.fail("api_key", "the change manager's approval pages (/approvals/...) are opened by a person in a browser, with no key: "
                        + "leave them out of the filter (shouldNotFilter).", "not 401", "401");
                return;
            }
            String src = Files.readString(Path.of("src/main/java/com/opsdesk/ApiKeyFilter.java"));
            if (!src.contains("MessageDigest.isEqual")) {
                R.fail("api_key", "compare keys with MessageDigest.isEqual: equals stops at the first different character, and the time it takes "
                        + "tells an attacker how much of a guess was right.");
                return;
            }
            R.pass("api_key", "No key or a wrong key gets 401 with WWW-Authenticate, on /mcp and on every other path except the approval pages; the right key gets in. The key comes from "
                    + "the environment and is compared in constant time.");
        });
    }
}
