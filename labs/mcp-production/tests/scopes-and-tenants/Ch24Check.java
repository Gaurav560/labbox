package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 24: what each token may do, and which team's things it may touch. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch24Check {

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();
    static final String MCP = "http://localhost:8080/mcp";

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

    static Modern as(String token) {
        var m = new Modern(PORT);
        m.extraHeaders.put("Authorization", "Bearer " + token);
        return m;
    }

    static String token(String sub, String team, String... scopes) {
        return team == null ? AUTH.token(MCP, List.of(scopes), sub, 300) : AUTH.token(MCP, List.of(scopes), sub, Map.of("team", team));
    }

    static final String RW_PAY = token("meera", "payments", "incidents:read", "incidents:write");
    static final String RW_GROWTH = token("arjun", "growth", "incidents:read", "incidents:write");

    @Test
    void toolScopes() {
        R.task("tool_scopes", () -> {
            var reader = as(token("assistant", null, "incidents:read"));
            var read = reader.tool("search_incidents", Map.of("service", "CHECKOUT"));
            if (read.status() != 200) {
                R.fail("tool_scopes", "a token with incidents:read must be able to read.", "200", read.status() + " " + read.last());
                return;
            }
            var list = reader.call("tools/list");
            if (list.status() != 200) {
                R.fail("tool_scopes", "tools/list (a request with no Mcp-Name header) failed: check the header is there before looking it up "
                        + "(Set.of(...).contains(null) throws).", "200", list.status() + "");
                return;
            }
            var write = reader.tool("acknowledge_incident", Map.of("id", "INC-2044", "engineer", "assistant"));
            String www = write.headers().getOrDefault("www-authenticate", List.of("")).get(0);
            if (write.status() != 403) {
                R.fail("tool_scopes", "a read-only token called acknowledge_incident. Write tools need SCOPE_incidents:write: match the Mcp-Name header "
                        + "in authorizeHttpRequests.", "403", write.status() + " " + write.last());
                return;
            }
            if (!www.contains("insufficient_scope") || !www.contains("scope=\"incidents:write\"")) {
                R.fail("tool_scopes", "the 403 should name the missing scope, so the client can ask for it: WWW-Authenticate: Bearer "
                        + "error=\"insufficient_scope\", scope=\"incidents:write\" (an accessDeniedHandler).", "error=\"insufficient_scope\", scope=\"incidents:write\"", www);
                return;
            }
            var noRead = as(token("tooling", null, "opsdesk:admin")).tool("search_incidents", Map.of("service", "CHECKOUT"));
            if (noRead.status() != 403) {
                R.fail("tool_scopes", "a token without incidents:read must not read incidents either.", "403", String.valueOf(noRead.status()));
                return;
            }
            var http = HttpClient.newHttpClient();
            int adminRead = http.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/admin/change-stop"))
                    .header("Authorization", "Bearer " + RW_PAY).build(), HttpResponse.BodyHandlers.ofString()).statusCode();
            int adminLead = http.send(HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + "/admin/change-stop"))
                    .header("Authorization", "Bearer " + token("lead", null, "incidents:read", "opsdesk:admin")).build(), HttpResponse.BodyHandlers.ofString()).statusCode();
            if (adminRead != 403 || adminLead != 200) {
                R.fail("tool_scopes", "the change-stop switch needs SCOPE_opsdesk:admin: an engineer's token is refused, the platform lead's is not.",
                        "403 then 200", adminRead + " then " + adminLead);
                return;
            }
            R.pass("tool_scopes", "Read tokens read; a write tool with a read token gets 403 naming incidents:write; the switch needs opsdesk:admin.");
        });
    }

    @Test
    void teamIsolation() {
        R.task("team_isolation", () -> {
            var growth = as(RW_GROWTH);
            var pay = as(RW_PAY);
            var other = growth.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "arjun")).result();
            if (!other.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a growth engineer acknowledged INC-2041, a payments incident. Only the incident's team (i.team()) may.",
                        "isError", Modern.text(other));
                return;
            }
            var own = pay.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "meera")).result();
            if (own.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a payments engineer may acknowledge INC-2041.", "acknowledged", Modern.text(own));
                return;
            }
            var foreign = pay.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check")).result();
            if (!foreign.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a payments engineer drafted a rollback of storefront, which the platform team owns (Teams.owner).",
                        "isError", Modern.text(foreign));
                return;
            }
            Matcher h = Pattern.compile("rb_[A-Za-z0-9_-]+").matcher(Modern.text(pay.tool("draft_rollback", Map.of("service", "CHECKOUT", "reason", "check")).result()));
            if (!h.find()) {
                R.fail("team_isolation", "a payments engineer should be able to draft a checkout rollback.");
                return;
            }
            var peek = as(token("ravi", "payments", "incidents:read", "incidents:write")).tool("draft_status", Map.of("handle", h.group())).result();
            if (!peek.path("isError").asBoolean(false) || !Modern.text(peek).startsWith("No draft")) {
                R.fail("team_isolation", "another engineer read meera's draft. A draft belongs to whoever made it: treat someone else's handle as "
                        + "unknown (\"No draft ...\"), in draft_status and in problem(...).", "No draft ...", Modern.text(peek));
                return;
            }
            var mine = pay.tool("draft_status", Map.of("handle", h.group())).result();
            if (mine.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "the engineer who made the draft must still see it.", "Draft rb_...", Modern.text(mine));
                return;
            }
            R.pass("team_isolation", "Each team acknowledges and drafts only its own; another engineer's draft looks like no draft at all.");
        });
    }
}
