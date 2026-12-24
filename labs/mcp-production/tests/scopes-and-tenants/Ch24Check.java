package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Chapter 7: what each token may do, and which team's things it may touch. */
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

    static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    static HttpResponse<String> get(String path, String token) throws Exception {
        var b = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + PORT + path)).timeout(Duration.ofSeconds(20));
        if (token != null) b.header("Authorization", "Bearer " + token);
        return HTTP.send(b.build(), HttpResponse.BodyHandlers.ofString());
    }

    /** A name as MCP may carry it in a header: wrapped, so that any character can travel. */
    static String wrapped(String name) {
        return "=?base64?" + Base64.getEncoder().encodeToString(name.getBytes(StandardCharsets.UTF_8)) + "?=";
    }

    static String www(Modern.Reply r) {
        return r.headers().getOrDefault("www-authenticate", List.of("")).get(0);
    }

    /** The four write tools, with arguments that change nothing even if the call gets through. */
    static final Map<String, Map<String, Object>> WRITE = new java.util.LinkedHashMap<>(Map.of());
    static {
        WRITE.put("acknowledge_incident", Map.of("id", "INC-1", "engineer", "assistant"));
        WRITE.put("draft_rollback", Map.of("service", "SEARCH", "reason", "check"));
        WRITE.put("rollback_deploy", Map.of("handle", "rb_doesnotexist"));
        WRITE.put("cancel_job", Map.of("id", "job_doesnotexist"));
    }

    @Test
    void toolScopes() {
        R.task("tool_scopes", () -> {
            var reader = as(token("assistant", null, "incidents:read"));
            var read = reader.tool("search_incidents", Map.of("service", "CHECKOUT"));
            if (read.status() != 200) {
                R.fail("tool_scopes", "a token with incidents:read must be able to read. Spring names the authority of a scope SCOPE_ plus the scope: "
                        + "SCOPE_incidents:read.", "200", read.status() + " " + read.last());
                return;
            }
            var list = reader.call("tools/list");
            if (list.status() != 200) {
                R.fail("tool_scopes", "tools/list (a request with no Mcp-Name header) failed: check the header is there before looking it up "
                        + "(Set.of(...).contains(null) throws).", "200", list.status() + "");
                return;
            }
            for (var w : WRITE.entrySet()) {
                var plain = reader.tool(w.getKey(), w.getValue());
                if (plain.status() != 403) {
                    R.fail("tool_scopes", "a token with only incidents:read called " + w.getKey() + ". The four write tools need SCOPE_incidents:write: "
                            + "match the Mcp-Name header in authorizeHttpRequests.", "403", plain.status() + " " + plain.last());
                    return;
                }
                if (!www(plain).contains("insufficient_scope") || !www(plain).contains("scope=\"incidents:write\"")) {
                    R.fail("tool_scopes", "the 403 for " + w.getKey() + " should name the missing scope, so the client can ask for it: WWW-Authenticate: "
                            + "Bearer error=\"insufficient_scope\", scope=\"incidents:write\" (an accessDeniedHandler).",
                            "error=\"insufficient_scope\", scope=\"incidents:write\"", www(plain));
                    return;
                }
                // The attack: the same call, with the tool's name wrapped in base64. MCP unwraps it, so the rule has to do so too.
                var attack = reader.call("tools/call", Map.of("name", w.getKey(), "arguments", w.getValue()), wrapped(w.getKey()));
                if (attack.status() != 403 || !www(attack).contains("scope=\"incidents:write\"")) {
                    R.fail("tool_scopes", "a caller with only incidents:read wrapped the tool's name in base64 (Mcp-Name: " + wrapped(w.getKey())
                            + ") and got past your rule: MCP unwraps the name and runs " + w.getKey() + ". Decode the header before you compare it, "
                            + "with McpHeaderDecoder.decodeValue(...).", "403, scope=\"incidents:write\"", attack.status() + " " + www(attack) + " " + attack.last());
                    return;
                }
            }
            var good = reader.call("tools/call", Map.of("name", "search_incidents", "arguments", Map.of("service", "CHECKOUT")), wrapped("search_incidents"));
            if (good.status() != 200) {
                R.fail("tool_scopes", "a read tool with a wrapped name was refused. MCP allows a wrapped name for any tool: decode it, and decide by the "
                        + "name inside.", "200", good.status() + " " + good.last());
                return;
            }
            var writer = as(RW_PAY).tool("acknowledge_incident", Map.of("id", "INC-1", "engineer", "meera"));
            if (writer.status() != 200) {
                R.fail("tool_scopes", "a token with incidents:read and incidents:write was refused at a write tool.", "200", writer.status() + " " + www(writer));
                return;
            }
            var noRead = as(token("tooling", null, "opsdesk:admin")).tool("search_incidents", Map.of("service", "CHECKOUT"));
            if (noRead.status() != 403) {
                R.fail("tool_scopes", "a token without incidents:read must not read incidents either.", "403", String.valueOf(noRead.status()));
                return;
            }
            if (!www(noRead).contains("scope=\"incidents:read\"")) {
                R.fail("tool_scopes", "this request only wanted to read, and the 403 asks for another scope. Name the scope that the request needed.",
                        "scope=\"incidents:read\"", www(noRead));
                return;
            }
            var engineer = get("/admin/change-stop", RW_PAY);
            int lead = get("/admin/change-stop", token("lead", null, "incidents:read", "opsdesk:admin")).statusCode();
            if (engineer.statusCode() != 403 || lead != 200) {
                R.fail("tool_scopes", "the change-stop switch needs SCOPE_opsdesk:admin: an engineer's token is refused, the platform lead's is not.",
                        "403 then 200", engineer.statusCode() + " then " + lead);
                return;
            }
            String asked = engineer.headers().firstValue("WWW-Authenticate").orElse("");
            if (!asked.contains("scope=\"opsdesk:admin\"")) {
                R.fail("tool_scopes", "the switch refused an engineer's token, but its 403 asks for the wrong scope.", "scope=\"opsdesk:admin\"", asked);
                return;
            }
            if (!asked.contains("resource_metadata=\"")) {
                R.fail("tool_scopes", "the 403 should also have the link to the metadata, as the 401 does: resource_metadata=\"...\".",
                        "resource_metadata=\".../.well-known/oauth-protected-resource\"", asked);
                return;
            }
            if (get("/approvals/CHG-1", null).statusCode() != 200) {
                R.fail("tool_scopes", "the change manager's approval pages must stay open: /approvals/** comes first, and needs nothing.", "200", "refused");
                return;
            }
            if (!get("/.well-known/oauth-protected-resource", null).body().contains("\"opsdesk:admin\"")) {
                R.fail("tool_scopes", "Opsdesk has a third scope now, and its metadata should list it: opsdesk:admin.", "scopes_supported with opsdesk:admin",
                        get("/.well-known/oauth-protected-resource", null).body());
                return;
            }
            R.pass("tool_scopes", "Read tokens read. All four write tools refuse them with 403 and name incidents:write, also when the tool's name comes "
                    + "wrapped in base64. The switch needs opsdesk:admin.");
        });
    }

    @Test
    void teamIsolation() {
        R.task("team_isolation", () -> {
            var growth = as(RW_GROWTH);
            var pay = as(RW_PAY);
            var opens = pay.tool("acknowledge_incident", Map.of("id", "INC-1", "engineer", "meera"));
            if (opens.status() != 200) {
                R.fail("team_isolation", "every call of an engineer is refused before it reaches a tool, so the teams cannot be checked yet. This token has "
                        + "incidents:read and incidents:write. Finish tool_scopes first.", "200", opens.status() + " " + www(opens));
                return;
            }
            var other = growth.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "arjun")).result();
            if (!other.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a growth engineer acknowledged INC-2041, a payments incident. Only the incident's team (i.team()) may.",
                        "isError", Modern.text(other));
                return;
            }
            var own = pay.tool("acknowledge_incident", Map.of("id", "INC-2041", "engineer", "meera")).result();
            if (own.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a payments engineer was refused at INC-2041, an incident of the payments team. caller.team() is an Optional, a box "
                        + "around the name: compare what is in it, not the box.", "INC-2041 acknowledged by meera.", Modern.text(own));
                return;
            }
            var foreign = pay.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check")).result();
            if (!foreign.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "a payments engineer drafted a rollback of storefront, which the platform team owns (Teams.owner).",
                        "isError", Modern.text(foreign));
                return;
            }
            String drafted = Modern.text(pay.tool("draft_rollback", Map.of("service", "CHECKOUT", "reason", "check")).result());
            Matcher h = Pattern.compile("rb_[A-Za-z0-9_-]+").matcher(drafted);
            if (!h.find()) {
                R.fail("team_isolation", "a payments engineer should be able to draft a checkout rollback: payments owns checkout. Compare the team's name, "
                        + "not the Optional around it.", "Draft rb_...", drafted);
                return;
            }
            var ravi = as(token("ravi", "payments", "incidents:read", "incidents:write"));
            var looked = ravi.tool("draft_status", Map.of("handle", h.group()));
            if (looked.status() != 200) {
                R.fail("team_isolation", "an engineer's call of draft_status is refused before it reaches the tool, so the drafts cannot be checked yet. This token "
                        + "has incidents:read and incidents:write. Finish tool_scopes first.", "200", looked.status() + " " + www(looked));
                return;
            }
            var peek = looked.result();
            if (!peek.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "another engineer read meera's draft. A draft belongs to whoever made it: treat someone else's handle as "
                        + "unknown (\"No draft ...\").", "No draft ...", Modern.text(peek));
                return;
            }
            if (!Modern.text(peek).startsWith("No draft")) {
                R.fail("team_isolation", "ravi asked for meera's draft and was refused, which is right. But the answer tells him that this draft exists. Answer "
                        + "exactly as for a handle that nobody made.", "No draft ...", Modern.text(peek));
                return;
            }
            ravi.capabilities = Map.of("elicitation", Map.of("form", Map.of()));
            var theft = ravi.tool("rollback_deploy", Map.of("handle", h.group())).result();
            if (!Modern.text(theft).startsWith("No draft")) {
                R.fail("team_isolation", "draft_status hides meera's draft from ravi, but with the same handle ravi can call rollback_deploy and gets the "
                        + "confirmation for it. Look for every place where RollbackDrafts looks up a draft by its handle.", "No draft ...",
                        theft.path("resultType").asString("") + " " + Modern.text(theft));
                return;
            }
            var mine = pay.tool("draft_status", Map.of("handle", h.group())).result();
            if (mine.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "the engineer who made the draft must still see it.", "Draft rb_...", Modern.text(mine));
                return;
            }
            R.pass("team_isolation", "Each team acknowledges and drafts only its own; another engineer's draft looks like no draft at all, to read and to carry out.");
        });
    }
}
