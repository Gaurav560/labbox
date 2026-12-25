package com.opsdesk.check;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;

import com.opsdesk.DeployStore;
import com.opsdesk.IncidentStore;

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

    @Autowired
    DeployStore deploys;

    @Autowired
    IncidentStore incidents;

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
            for (var t : List.of("start_log_export", "job_status", "draft_status")) {
                var r = reader.tool(t, t.equals("start_log_export") ? Map.of("service", "CHECKOUT", "hours", 1) : t.equals("job_status") ? Map.of("id", "job_doesnotexist") : Map.of("handle", "rb_doesnotexist"));
                if (r.status() != 200) {
                    R.fail("tool_scopes", "a token with incidents:read was refused at " + t + ". Four tools need incidents:write: " + String.join(", ", WRITE.keySet())
                            + ". Everything else needs incidents:read.", "200", r.status() + " " + www(r));
                    return;
                }
            }
            for (var w : WRITE.entrySet()) {
                var nobody = new Modern(PORT).tool(w.getKey(), w.getValue());
                if (nobody.status() != 401) {
                    R.fail("tool_scopes", "a caller without any token called " + w.getKey() + " and did not get the 401 of chapter 6. Every rule but the one for /approvals/** needs a token with a scope.",
                            "401", nobody.status() + " " + nobody.last());
                    return;
                }
                var plain = reader.tool(w.getKey(), w.getValue());
                if (plain.status() == 401) {
                    R.fail("tool_scopes", "a token with only incidents:read was refused at " + w.getKey() + ", which is right, but with 401. That says that the token is not valid, and the client would "
                            + "sign in again for nothing. The token is good and a right is missing: the status for that is 403.", "403", "401");
                    return;
                }
                if (plain.status() != 403) {
                    R.fail("tool_scopes", "a token with only incidents:read called " + w.getKey() + ". The four write tools need SCOPE_incidents:write: "
                            + "match the Mcp-Name header in authorizeHttpRequests.", "403", plain.status() + " " + plain.last());
                    return;
                }
                if (www(plain).contains("SCOPE_")) {
                    R.fail("tool_scopes", "the 403 names Spring's authority. A client asks the sign-in service for a scope, and there it is called incidents:write: SCOPE_ is only Spring's word in front of it.",
                            "scope=\"incidents:write\"", www(plain));
                    return;
                }
                if (!www(plain).contains("insufficient_scope") || !www(plain).contains("scope=\"incidents:write\"")) {
                    R.fail("tool_scopes", "the 403 for " + w.getKey() + " should name the missing scope, so the client can ask for it: WWW-Authenticate: "
                            + "Bearer error=\"insufficient_scope\", scope=\"incidents:write\" (an accessDeniedHandler).",
                            "error=\"insufficient_scope\", scope=\"incidents:write\"", www(plain));
                    return;
                }
                if (!www(plain).contains("resource_metadata=\"")) {
                    R.fail("tool_scopes", "the 403 for " + w.getKey() + " should also have the link to the metadata, as the 401 does: resource_metadata=\"...\".",
                            "resource_metadata=\".../.well-known/oauth-protected-resource\"", www(plain));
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
            Matcher link = Pattern.compile("resource_metadata=\"([^\"]+)\"").matcher(asked);
            var meta = link.find() ? HTTP.send(HttpRequest.newBuilder(URI.create(link.group(1))).timeout(Duration.ofSeconds(20)).build(), HttpResponse.BodyHandlers.ofString()) : null;
            if (meta == null || meta.statusCode() != 200 || !meta.body().contains("scopes_supported")) {
                R.fail("tool_scopes", "the 403 has a link to the metadata, and there is no metadata behind it. It is the same address as in chapter 6's 401.",
                        "http://127.0.0.1:" + PORT + "/.well-known/oauth-protected-resource", asked);
                return;
            }
            if (meta.body().contains("incidents:write") || meta.body().contains("opsdesk:admin")) {
                R.fail("tool_scopes", "the metadata now names more than the scope to begin with, and a client asks for everything on that list. Leave incidents:read alone there: "
                        + "your 403 names the others when somebody needs them.", "scopes_supported: [incidents:read]", meta.body());
                return;
            }
            var refused = reader.tool("cancel_job", WRITE.get("cancel_job"));
            if (refused.last().isEmpty()) {
                R.fail("tool_scopes", "the 403 is right, and its body is empty. Add a short JSON body for people who read along: which scope this needs.",
                        "{\"error\":\"This needs the scope incidents:write. ...\"}", "no JSON body");
                return;
            }
            R.pass("tool_scopes", "Read tokens read. All four write tools refuse them with 403 and name incidents:write, also when the tool's name comes "
                    + "wrapped in base64. The switch needs opsdesk:admin.");
        });
    }

    @Test
    void teamIsolation() {
        R.task("team_isolation", () -> {
            String before = deploys.current("search");
            var growth = as(RW_GROWTH);
            var pay = as(RW_PAY);
            var opens = pay.tool("acknowledge_incident", Map.of("id", "INC-1", "engineer", "meera"));
            if (opens.status() != 200) {
                R.fail("team_isolation", "every call of an engineer is refused before it reaches a tool, so the teams cannot be checked yet. This token has "
                        + "incidents:read and incidents:write. Finish tool_scopes first.", "200", opens.status() + " " + www(opens));
                return;
            }
            var nobody = as(token("assistant", null, "incidents:read", "incidents:write"));       // a token without a team
            // INC-2041 is on checkout and belongs to payments. INC-2043 is on checkout, too, and belongs to growth.
            for (var c : new Object[][] {{"a growth engineer", growth, "INC-2041", "payments"}, {"a caller without a team", nobody, "INC-2041", "payments"}, {"a payments engineer", pay, "INC-2043", "growth"}}) {
                var r = ((Modern) c[1]).tool("acknowledge_incident", Map.of("id", c[2], "engineer", "stranger"));
                String said = r.status() == 200 && r.result().has("content") ? Modern.text(r.result()) : r.status() + " " + r.last();
                boolean error = r.result().path("isError").asBoolean(false);
                if (!error && (!said.toLowerCase(Locale.ROOT).contains((String) c[3]) || said.contains("already acknowledged"))) {
                    R.fail("team_isolation", c[0] + " got through to " + c[2] + ", an incident of the " + c[3] + " team. Only the incident's team (i.team()) may."
                            + (c[2].equals("INC-2043") ? " Its service, checkout, is payments'; the incident itself is growth's." : ""), "isError, and whose incident it is", said);
                    return;
                }
                if (incidents.acknowledgedBy((String) c[2]).orElse("").equals("stranger")) {
                    R.fail("team_isolation", c[0] + " was refused at " + c[2] + ", and the incident is acknowledged all the same. Ask for the team first, and change something afterwards.",
                            c[2] + " as it was", "acknowledged by the caller who was refused");
                    return;
                }
                if (!said.toLowerCase(Locale.ROOT).contains((String) c[3])) {
                    R.fail("team_isolation", c[0] + " tried to acknowledge " + c[2] + ". It did not work, which is right; the answer should say whose incident it is" + (nobody == c[1]
                            ? ". This token has no team, so caller.team() is an empty box: orElse, map or filter look inside without breaking, and get() breaks." : ", so that the caller knows whom to ask."),
                            "isError, with the name of the " + c[3] + " team", said);
                    return;
                }
                if (!error) {
                    R.fail("team_isolation", c[0] + " was refused at " + c[2] + ", but isError is false, so a client takes it for a success. Every refusal is a Results.error.", "isError true", said);
                    return;
                }
            }
            for (var c : new Object[][] {{"a payments engineer", pay, "INC-2041", "meera"}, {"a growth engineer", growth, "INC-2043", "arjun"}}) {
                var own = ((Modern) c[1]).tool("acknowledge_incident", Map.of("id", c[2], "engineer", c[3])).result();
                if (own.path("isError").asBoolean(false) || own.isMissingNode()) {
                    R.fail("team_isolation", c[0] + " was refused at " + c[2] + ", an incident of that engineer's own team. " + (c[2].equals("INC-2043") ? "INC-2043 is on checkout but belongs to growth: compare with the incident's team, "
                            + "not with the owner of its service." : "This token says team payments. caller.team() is an Optional, a box around that name: compare what is in the box with the incident's team, not the box itself, and not "
                            + "who the person is."), c[2] + " acknowledged by " + c[3] + ".", Modern.text(own));
                    return;
                }
            }
            var foreign = pay.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check")).result();
            var homeless = nobody.tool("draft_rollback", Map.of("service", "CHECKOUT", "reason", "check")).result();
            for (var c : new Object[][] {{"a payments engineer", foreign, "storefront", "platform"}, {"a caller without a team", homeless, "checkout", "payments"}}) {
                var r = (JsonNode) c[1];
                String said = Modern.text(r);
                if (said.contains("rb_") || !r.path("isError").asBoolean(false) && !said.contains((String) c[3])) {
                    R.fail("team_isolation", c[0] + " drafted a rollback of " + c[2] + ", which the " + c[3] + " team owns (Teams.owner).", "isError, and whose service it is", said);
                    return;
                }
                if (!said.toLowerCase(Locale.ROOT).contains((String) c[3])) {
                    R.fail("team_isolation", c[0] + " tried to draft a rollback of " + c[2] + ". It did not work, which is right; the answer should say whose service it is" + (homeless == r
                            ? ". This token has no team, so caller.team() is an empty box: orElse, map or filter look inside without breaking, and get() breaks." : ", so that the caller knows whom to ask."),
                            "isError, with the name of the " + c[3] + " team", said);
                    return;
                }
                if (!r.path("isError").asBoolean(false)) {
                    R.fail("team_isolation", c[0] + " may not draft a rollback of " + c[2] + ", and the answer says so. But isError is false, so a client takes it for a success. Every refusal is a Results.error.",
                            "isError true", said);
                    return;
                }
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
            String unknown = "rb_" + "A".repeat(22), known = h.group();
            String none = Modern.text(ravi.tool("draft_status", Map.of("handle", unknown)).result()).replace(unknown, "rb_...");
            if (!Modern.text(peek).replace(known, "rb_...").equals(none)) {
                R.fail("team_isolation", "ravi asked for meera's draft and was refused, which is right. But the answer tells him that this draft exists: it is not what he gets for a handle that nobody "
                        + "made. Give both the same sentence.", none, Modern.text(peek));
                return;
            }
            // And to carry it out. search is growth's and not in the change freeze, so a draft for it gets as far as the confirmation.
            var form = Map.<String, Object>of("elicitation", Map.of("form", Map.of()));
            ravi.capabilities = form;
            growth.capabilities = form;
            Matcher a = Pattern.compile("rb_[A-Za-z0-9_-]+").matcher(Modern.text(growth.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check")).result()));
            if (!a.find()) {
                R.fail("team_isolation", "a growth engineer should be able to draft a rollback of search: growth owns it (Teams.owner).", "Draft rb_...", "no draft");
                return;
            }
            String his = a.group();
            var theft = ravi.tool("rollback_deploy", Map.of("handle", his));
            String said = Modern.text(theft.result()), no = Modern.text(ravi.tool("rollback_deploy", Map.of("handle", unknown)).result()).replace(unknown, "rb_...");
            if (theft.result().path("resultType").asString("").equals("input_required")) {
                R.fail("team_isolation", "draft_status hides other engineers' drafts from ravi, but with the handle of arjun's draft ravi can call rollback_deploy and gets the "
                        + "confirmation for it. Look for every place where RollbackDrafts looks up a draft by its handle.", no, "input_required");
                return;
            }
            if (!said.replace(his, "rb_...").equals(no)) {
                R.fail("team_isolation", "ravi called rollback_deploy with arjun's draft and was refused, which is right. But the answer is not what he gets for a handle that nobody made, so it tells him "
                        + "that the draft exists.", no, said);
                return;
            }
            var asks = growth.tool("rollback_deploy", Map.of("handle", his));
            if (!asks.result().path("resultType").asString("").equals("input_required")) {
                R.fail("team_isolation", "the engineer who made the draft can no longer carry it out: rollback_deploy should ask for the confirmation, as before.", "input_required",
                        asks.result().path("resultType").asString("") + " " + Modern.text(asks.result()));
                return;
            }
            // arjun is asked, and ravi brings the answer to arjun's question.
            ravi.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", his), "inputResponses", Map.of("confirm", Map.of("action", "accept", "content", Map.of("confirm", true))),
                    "requestState", asks.result().path("requestState").asString("")), "rollback_deploy");
            String runs = deploys.current("search");
            if (!runs.equals(before)) {
                R.fail("team_isolation", "rollback_deploy asked arjun to confirm his draft, and ravi sent the answer: search was rolled back for him. Whose draft it is matters on the second call too, "
                        + "the one that brings the answer.", "No draft ...", "search runs " + runs);
                return;
            }
            var mine = pay.tool("draft_status", Map.of("handle", known)).result();
            if (mine.path("isError").asBoolean(false)) {
                R.fail("team_isolation", "the engineer who made the draft must still see it.", "Draft rb_...", Modern.text(mine));
                return;
            }
            R.pass("team_isolation", "Each team acknowledges and drafts only its own; another engineer's draft looks like no draft at all, to read and to carry out.");
        });
    }
}
