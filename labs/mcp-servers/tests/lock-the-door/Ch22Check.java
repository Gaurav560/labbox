package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 13: who may knock, and who may come in. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@ExtendWith(OutputCaptureExtension.class)
class Ch22Check {

    static final int PORT = Ports.free();
    static final String KEY = System.getenv().getOrDefault("OPSDESK_API_KEY", "");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("opsdesk.allowed-origins", () -> "https://ops.kaveri.cloud,https://status.kaveri.cloud");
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
        var request = b.POST(HttpRequest.BodyPublishers.ofString(DISCOVER)).build();
        try {
            return HTTP.send(request, HttpResponse.BodyHandlers.ofString());
        } catch (java.io.IOException e) { // the server closed the connection we wanted to use again (a filter that goes on behind chain.doFilter)
            return HttpClient.newHttpClient().send(request, HttpResponse.BodyHandlers.ofString());
        }
    }

    @org.springframework.beans.factory.annotation.Autowired
    com.opsdesk.IncidentStore incidents;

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
            if (plain == 421) {
                R.fail("origin_check", "a request addressed to an allowed host was refused. The check starts Opsdesk on port " + PORT + " and names that "
                        + "host in opsdesk.allowed-hosts: give your validator the list from the configuration (the field allowedHosts), not a list "
                        + "written in the code.", "200", "421");
                return;
            }
            if (plain != 200) {
                R.fail("origin_check", "a request with no Origin from an allowed host should work.", "200", plain + "");
                return;
            }
            if (dashboard.statusCode() != 200) {
                R.fail("origin_check", "the operations dashboard (Origin https://ops.kaveri.cloud) is refused. Add a ServerHttpHeaderValidator bean "
                        + "built with DefaultServerTransportSecurityValidator.builder().allowedOrigins(allowedOrigins). (Is the method there already? Then look whether "
                        + "@Bean stands above it.)", "200", dashboard.statusCode() + " " + dashboard.body());
                return;
            }
            int second = discover(Map.of("Authorization", "Bearer " + KEY, "Origin", "https://status.kaveri.cloud")).statusCode();
            if (second != 200) {
                R.fail("origin_check", "the dashboard gets in, but a second page does not. The check put https://status.kaveri.cloud into opsdesk.allowed-origins as well: "
                        + "give your validator the list from the configuration (the field allowedOrigins), not an address written in the code.", "200", second + "");
                return;
            }
            if (evil.statusCode() != 403) {
                R.fail("origin_check", "a page on http://evil.example must be refused (403): allow only the configured origins.", "403", evil.statusCode() + "");
                return;
            }
            var alike = discover(Map.of("Authorization", "Bearer " + KEY, "Origin", "https://ops.kaveri.cloud.evil.example"));
            if (alike.statusCode() != 403) {
                R.fail("origin_check", "https://ops.kaveri.cloud.evil.example only begins like the dashboard's address: it is a page of evil.example. "
                        + "Compare the whole origin.", "403", alike.statusCode() + "");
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
    void apiKey(CapturedOutput log) {
        R.task("api_key", () -> {
            String props = Files.readString(Path.of("src/main/resources/application.properties"));
            var line = props.lines().filter(l -> l.startsWith("opsdesk.api-key")).findFirst().orElse("");
            if (!line.contains("${")) {
                R.fail("api_key", "the API key must come from the environment, not from this file: give opsdesk.api-key the value ${OPSDESK_API_KEY} in "
                        + "application.properties.", "${OPSDESK_API_KEY}", line.isEmpty() ? "(no line opsdesk.api-key)" : line.contains("lab-only") ? "a key written in the file" : line);
                return;
            }
            if (!line.contains("${OPSDESK_API_KEY")) {
                R.fail("api_key", "opsdesk.api-key names another environment variable. This lab puts the key into OPSDESK_API_KEY: write exactly that name "
                        + "between ${ and }.", "${OPSDESK_API_KEY}", line);
                return;
            }
            if (line.matches(".*\\$\\{[^}:]*:.*")) {
                R.fail("api_key", "opsdesk.api-key has a default value (what stands after the colon). Leave the colon and the default out: when the "
                        + "variable is missing, Opsdesk must not start with a key that everyone can read, or with an empty one.", "${OPSDESK_API_KEY}", line);
                return;
            }
            var none = discover(Map.of());
            String challenge = none.headers().firstValue("WWW-Authenticate").orElse("");
            if (none.statusCode() != 401 || !challenge.toLowerCase().startsWith("bearer")) {
                // HTTP 500 has two usual reasons: the missing header (null), or a refusal that is not the end of the method.
                boolean always = none.statusCode() == 500 && discover(Map.of("Authorization", "Bearer " + KEY + "x")).statusCode() == 500;
                R.fail("api_key", always ? "a request with a wrong key and one with no key both end with HTTP 500. After writing the refusal, leave the method with return: "
                                + "without it, chain.doFilter runs too and tries to answer a second time."
                                : none.statusCode() == 500 ? "a request with no Authorization header at all made your filter fail (HTTP 500): getHeader gives null then. Answer 401."
                                : "a request with no key should get 401 with the header WWW-Authenticate: Bearer realm=\"opsdesk\", before MCP sees it.",
                        "401, WWW-Authenticate: Bearer ...", none.statusCode() + ", " + (challenge.isEmpty() ? "no WWW-Authenticate header" : "WWW-Authenticate: " + challenge));
                return;
            }
            if (!challenge.replace(" ", "").toLowerCase().contains("realm=\"opsdesk\"")) {
                R.fail("api_key", "the header WWW-Authenticate says which way of signing in is meant, and for what: Bearer realm=\"opsdesk\". The realm is missing or has another name.",
                        "Bearer realm=\"opsdesk\"", challenge);
                return;
            }
            if (none.body().contains(KEY)) {
                R.fail("api_key", "the refusal contains Opsdesk's real key, so whoever knocks can read it there. Say how to send a key, never which one.", "a text without the key", "a text with the key in it");
                return;
            }
            if (!none.body().strip().matches("(?s)[{\\[\"].+")) {
                R.fail("api_key", "the refusal has its status and its header, but no JSON text that says what to send. Write a short one into the answer, like the filter in "
                        + "the lesson does.", "a JSON text, like {\"error\": ...}", none.body().isBlank() ? "(an empty body)" : none.body());
                return;
            }
            // The refused request must stop at the door: neither the answer nor a change may come through.
            String write = "{\"jsonrpc\":\"2.0\",\"id\":2,\"method\":\"tools/call\",\"params\":{\"name\":\"acknowledge_incident\",\"arguments\":"
                    + "{\"id\":\"INC-2044\",\"engineer\":\"stranger\"}," + DISCOVER.substring(DISCOVER.indexOf("\"_meta\""), DISCOVER.length() - 1) + "}";
            var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/mcp")).header("Content-Type", "application/json")
                    .header("Accept", "application/json, text/event-stream").header("MCP-Protocol-Version", "2026-07-28")
                    .header("Mcp-Method", "tools/call").header("Mcp-Name", "acknowledge_incident");
            HTTP.send(b.POST(HttpRequest.BodyPublishers.ofString(write)).build(), HttpResponse.BodyHandlers.ofString());
            if (none.body().contains("supportedVersions") || !incidents.find("INC-2044").orElseThrow().status().equals("OPEN")) {
                R.fail("api_key", "a request with no key got its 401, but it went on to Opsdesk all the same, and a stranger could acknowledge INC-2044. After "
                        + "writing the refusal, leave the method with return, so that chain.doFilter does not run.");
                return;
            }
            var wrongs = new java.util.LinkedHashMap<String, String>();
            wrongs.put("the key with one more character", "Bearer " + KEY + "x");
            wrongs.put("the first half of the key", "Bearer " + KEY.substring(0, KEY.length() / 2));
            wrongs.put("one more character in front of the key", "Bearer x" + KEY);
            wrongs.put("the right key, but behind the word Basic", "Basic " + KEY);
            wrongs.put("the key in capital letters", "Bearer " + KEY.toUpperCase());
            wrongs.put("another kind of sign-in (Basic ...)", "Basic b3BzOm9wcw==");
            wrongs.put("a header of three letters", "abc");
            for (var w : wrongs.entrySet()) {
                var answer = discover(Map.of("Authorization", w.getValue()));
                int got = answer.statusCode();
                if (got != 401) {
                    R.fail("api_key", (got == 500 ? "this Authorization header made your filter fail: " : "this Authorization header must be refused: ") + w.getKey()
                            + (got == 500 ? ". Look whether the header begins with \"Bearer \" before you cut it." : "."), "401", got + "");
                    return;
                }
                if (answer.headers().firstValue("WWW-Authenticate").isEmpty()) {
                    R.fail("api_key", "a request with no key gets the whole refusal, but this one gets a 401 without WWW-Authenticate: " + w.getKey()
                            + ". Give every refused request the same answer.", "401, WWW-Authenticate: Bearer ...", "401, no WWW-Authenticate header");
                    return;
                }
            }
            int before = log.getAll().length();
            var right = discover(Map.of("Authorization", "Bearer " + KEY));
            if (right.statusCode() == 421) {
                R.fail("api_key", "the right key opens the filter, but the host check of the first task then refused the request (HTTP 421). Finish the first "
                        + "task, \"the right pages and names\", before this one.", "200", "421");
                return;
            }
            if (right.statusCode() != 200) {
                R.fail("api_key", "a request with the right key must get in: Authorization: Bearer, one space, the key.", "200", right.statusCode() + " " + right.body());
                return;
            }
            // A method that goes on behind chain.doFilter tries to answer twice. The server writes that to its log after the good answer has gone out.
            for (int i = 0; i < 10 && !log.getAll().substring(before).contains("IllegalStateException"); i++) Thread.sleep(50);
            if (log.getAll().substring(before).contains("IllegalStateException")) {
                R.fail("api_key", "the right key gets in, but then your filter tries to write the refusal as well: the log gets an exception with every good request, and the "
                        + "server closes the connection. After chain.doFilter the method goes on: leave it with return there, or put the refusal into an else.", "a quiet log",
                        log.getAll().substring(before).lines().filter(l -> l.contains("IllegalStateException")).findFirst().orElse(""));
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
            String src = "";
            try (var files = Files.walk(Path.of("src/main/java"))) { // the comparison may stand in a class of its own
                for (Path f : files.filter(p -> p.toString().endsWith(".java")).toList()) {
                    src += Files.readString(f).replaceAll("(?s)/\\*.*?\\*/", "").replaceAll("(?m)//.*$", ""); // the code without its comments
                }
            }
            if (!src.contains("isEqual(")) {
                R.fail("api_key", "compare keys with MessageDigest.isEqual: equals stops at the first different character, and the time it takes "
                        + "tells an attacker how much of a guess was right.");
                return;
            }
            R.pass("api_key", "No key or a wrong key gets 401 with WWW-Authenticate, on /mcp and on every other path except the approval pages; the right key gets in. The key comes from "
                    + "the environment and is compared in constant time.");
        });
    }
}
