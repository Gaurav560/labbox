package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;

import com.opsdesk.DeployStore;
import com.opsdesk.OpsdeskApplication;

/** Chapter 3: a confirmation that travels in the requests, and two copies of Opsdesk that share a sealing key. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch19Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    static final Path SHARED;
    static ConfigurableApplicationContext second;

    static {
        try {
            SHARED = Files.createTempDirectory("ch19-shared");
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        System.setProperty("OPSDESK_STATE_SECRET", "check-secret-6f1c0b2e9d4a4f7e8b3c5d6e7f8a9b0c");
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("opsdesk.shared-dir", SHARED::toString);
    }

    @AfterAll
    static void stop() {
        if (second != null) second.close();
    }

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    static final Pattern HANDLE = Pattern.compile("\\b(rb_[A-Za-z0-9_-]+)");
    static final Map<String, Object> FORM = Map.of("elicitation", Map.of("form", Map.of()));

    static String draft(Modern m, String service) throws Exception {
        Matcher h = HANDLE.matcher(Modern.text(m.tool("draft_rollback", Map.of("service", service, "reason", "check")).result()));
        return h.find() ? h.group(1) : null;
    }

    /** The retry: same tool, the answer under "confirm", and the request state echoed back unchanged. */
    static Modern.Reply retry(Modern m, String handle, Map<String, Object> answer, String state) throws Exception {
        return m.call("tools/call", Map.of("name", "rollback_deploy", "arguments", Map.of("handle", handle),
                "inputResponses", Map.of("confirm", answer), "requestState", state), "rollback_deploy");
    }

    static final Map<String, Object> YES = Map.of("action", "accept", "content", Map.of("confirm", true));

    @Test
    void inputRequired() {
        R.task("input_required", () -> {
            var m = new Modern(port);
            m.capabilities = FORM;
            String h = draft(m, "STOREFRONT");
            var first = m.tool("rollback_deploy", Map.of("handle", String.valueOf(h)));
            JsonNode r = first.result();
            if (!"input_required".equals(r.path("resultType").asString())) {
                R.fail("input_required", "rollback_deploy should first ask the engineer: return an InputRequiredResult with a \"confirm\" form and "
                        + "the handle as requestState.", "resultType input_required", first.last().toString());
                return;
            }
            JsonNode ask = r.path("inputRequests").path("confirm");
            String message = ask.path("params").path("message").asString("");
            if (!"elicitation/create".equals(ask.path("method").asString()) || !message.contains("storefront") || !message.contains("v302")
                    || !message.contains("v301") || r.path("requestState").asString("").isEmpty()) {
                R.fail("input_required", "the input request \"confirm\" should be an elicitation form whose message names the service and both "
                        + "versions, with requestState set.", "confirm: Roll storefront back from v302 to v301 ...", r.toString());
                return;
            }
            if (!deploys.current("storefront").equals("v302")) {
                R.fail("input_required", "nothing may change before the engineer answers, but storefront was rolled back.");
                return;
            }
            String state = r.path("requestState").asString();
            String other = draft(m, "SEARCH");
            var swapped = retry(m, String.valueOf(other), YES, state);
            if (!deploys.current("search").equals("v151") || !swapped.result().path("isError").asBoolean(false)) {
                R.fail("input_required", "a confirmation given for one draft was used for another (the state said " + h + ", the argument " + other
                        + "). Spring AI's sealed state is bound to the tool, not to its arguments: compare ctx.requestState() with the handle and refuse.",
                        "isError, search still v151", swapped.last().toString());
                return;
            }
            var no = retry(m, h, Map.of("action", "decline"), state);
            if (!deploys.current("storefront").equals("v302") || !Modern.text(no.result()).contains("v302")) {
                R.fail("input_required", "on decline nothing may change, and the answer should say storefront still runs v302.", "... still runs v302", no.last().toString());
                return;
            }
            var yes = retry(m, h, YES, state);
            if (!deploys.current("storefront").equals("v301") || yes.result().path("isError").asBoolean(false)) {
                R.fail("input_required", "on accept with confirm ticked, roll back (ctx.inputResponse(\"confirm\", Map.class) holds the answer).",
                        "storefront on v301", deploys.current("storefront") + ": " + yes.last());
                return;
            }
            var again = retry(m, h, YES, state);
            if (!again.result().path("isError").asBoolean(false)) {
                R.fail("input_required", "the same confirmation was accepted twice. Sealed state can be replayed until it expires; the draft must be "
                        + "used up (drafts.use) and checked on every retry.", "isError: already carried out", again.last().toString());
                return;
            }
            R.pass("input_required", "rollback_deploy asked first (input_required, with the handle as request state), refused a confirmation "
                    + "for another draft and a replay, kept storefront on decline, and rolled back on confirm.");
        });
    }

    @Test
    void twoReplicas() {
        R.task("two_replicas", () -> {
            String props = Files.readString(Path.of("src/main/resources/application.properties"));
            var line = props.lines().filter(l -> l.startsWith("spring.ai.mcp.server.modern.request-state-secret")).findFirst().orElse("");
            if (line.isEmpty()) {
                R.fail("two_replicas", "set spring.ai.mcp.server.modern.request-state-secret, so every copy seals and opens state with the same key.");
                return;
            }
            if (!line.contains("${")) {
                R.fail("two_replicas", "the request-state key is written in application.properties. Secrets come from the environment: "
                        + "spring.ai.mcp.server.modern.request-state-secret=${OPSDESK_STATE_SECRET}.", "${OPSDESK_STATE_SECRET}", line);
                return;
            }
            int port2 = Ports.free();
            second = new SpringApplicationBuilder(OpsdeskApplication.class)
                    .run("--server.port=" + port2, "--opsdesk.allowed-hosts=127.0.0.1:" + port2, "--opsdesk.shared-dir=" + SHARED,
                            "--spring.main.banner-mode=off");
            var a = new Modern(port);
            var b = new Modern(port2);
            a.capabilities = FORM;
            b.capabilities = FORM;
            String h = draft(a, "SEARCH");
            var first = a.tool("rollback_deploy", Map.of("handle", String.valueOf(h)));
            String state = first.result().path("requestState").asString("");
            var done = retry(b, h, YES, state);
            var deploysB = second.getBean(DeployStore.class);
            if (done.error().has("code") || !deploysB.current("search").equals("v150")) {
                R.fail("two_replicas", "the first request went to one copy and the retry to another, which could not finish it.",
                        "search rolled back by the second copy", done.last().toString());
                return;
            }
            R.pass("two_replicas", "Copy A asked for the confirmation, copy B finished the rollback: the same key opened A's sealed state, and the "
                    + "draft came from the shared store. The key itself comes from the environment.");
        });
    }
}
