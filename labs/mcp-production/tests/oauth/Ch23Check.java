package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 23: Opsdesk as an OAuth resource server, with a fake sign-in service that signs tokens for the check. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch23Check {

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();
    static final String MCP = "http://localhost:8080/mcp";
    static final HttpClient HTTP = HttpClient.newHttpClient();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", AUTH::issuer);
        r.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", AUTH::jwks);
    }

    @AfterAll
    static void stop() {
        AUTH.stop();
    }

    static final String DISCOVER = "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"server/discover\",\"params\":{\"_meta\":{"
            + "\"io.modelcontextprotocol/protocolVersion\":\"2026-07-28\",\"io.modelcontextprotocol/clientInfo\":{\"name\":\"check\",\"version\":\"1\"},"
            + "\"io.modelcontextprotocol/clientCapabilities\":{}}}}";

    static HttpResponse<String> discover(String token) throws Exception {
        var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/mcp"))
                .header("Content-Type", "application/json").header("Accept", "application/json, text/event-stream")
                .header("MCP-Protocol-Version", "2026-07-28").header("Mcp-Method", "server/discover");
        if (token != null) b.header("Authorization", "Bearer " + token);
        return HTTP.send(b.POST(HttpRequest.BodyPublishers.ofString(DISCOVER)).build(), HttpResponse.BodyHandlers.ofString());
    }

    static final List<String> READ = List.of("incidents:read");

    @Test
    void resourceMetadata() {
        R.task("resource_metadata", () -> {
            var good = discover(AUTH.token(MCP, READ, "check-engineer", 300));
            if (good.statusCode() != 200) {
                String why = good.body().contains("API key") ? "ApiKeyFilter still wants the shared key: delete ApiKeyFilter.java, tokens replace it."
                        : "a valid token from the sign-in service was refused. Require a JWT with oauth2ResourceServer(o -> o.jwt(...)).";
                R.fail("resource_metadata", why, "200", good.statusCode() + " " + good.body());
                return;
            }
            var none = discover(null);
            String www = none.headers().firstValue("WWW-Authenticate").orElse("");
            if (none.statusCode() != 401 || !www.contains("resource_metadata=") || !www.contains("/.well-known/oauth-protected-resource")) {
                R.fail("resource_metadata", "a request with no token must get 401, and its WWW-Authenticate must point to the protected resource "
                        + "metadata (Spring Security does it once protectedResourceMetadata is configured).",
                        "401, WWW-Authenticate: Bearer resource_metadata=\".../.well-known/oauth-protected-resource\"", none.statusCode() + " " + www);
                return;
            }
            var meta = HTTP.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/.well-known/oauth-protected-resource/mcp")).build(),
                    HttpResponse.BodyHandlers.ofString());
            JsonNode m = meta.statusCode() == 200 ? JSON.readTree(meta.body()) : JSON.createObjectNode();
            if (!m.path("authorization_servers").toString().contains(AUTH.issuer())) {
                R.fail("resource_metadata", "the metadata must name the sign-in service in authorization_servers: use the issuer-uri setting "
                        + "(@Value), not a written address.", AUTH.issuer(), meta.statusCode() + " " + meta.body());
                return;
            }
            if (!m.path("scopes_supported").toString().contains("incidents:read") || m.path("tls_client_certificate_bound_access_tokens").asBoolean(false)) {
                R.fail("resource_metadata", "list the scopes (incidents:read, incidents:write), and say tlsClientCertificateBoundAccessTokens(false): "
                        + "Opsdesk does not bind tokens to TLS certificates, and the metadata must not claim it does.", "scopes, false", m.toString());
                return;
            }
            R.pass("resource_metadata", "No token: 401 pointing to the metadata; the metadata names the sign-in service and the scopes; a token "
                    + "from the sign-in service gets in.");
        });
    }

    @Test
    void audienceCheck() {
        R.task("audience_check", () -> {
            String props = Files.readString(Path.of("src/main/resources/application.properties"));
            if (!props.contains("spring.security.oauth2.resourceserver.jwt.audiences")) {
                R.fail("audience_check", "set spring.security.oauth2.resourceserver.jwt.audiences=http://localhost:8080/mcp: Spring then refuses "
                        + "tokens made for any other service.");
                return;
            }
            var cases = Map.of(
                    "a token for the metrics dashboard (aud http://localhost:3000)", AUTH.token("http://localhost:3000", READ, "check-engineer", 300),
                    "a token with no audience", AUTH.token(null, READ, "check-engineer", 300),
                    "an expired token", AUTH.token(MCP, READ, "check-engineer", -120),
                    "a token signed with a key the sign-in service never published", AUTH.forged(MCP, READ, "check-engineer"));
            for (var c : cases.entrySet()) {
                var r = discover(c.getValue());
                if (r.statusCode() != 401) {
                    R.fail("audience_check", c.getKey() + " was accepted. Only tokens signed by the sign-in service, still valid, and made for Opsdesk "
                            + "may get in.", "401", String.valueOf(r.statusCode()));
                    return;
                }
            }
            if (discover(AUTH.token(MCP, READ, "check-engineer", 300)).statusCode() != 200) {
                R.fail("audience_check", "a good token for http://localhost:8080/mcp was refused; check the audiences value.");
                return;
            }
            R.pass("audience_check", "Tokens for another service, with no audience, expired, or signed with an unknown key all get 401; a token "
                    + "made for Opsdesk gets in.");
        });
    }
}
