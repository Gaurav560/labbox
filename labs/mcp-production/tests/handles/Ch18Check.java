package com.opsdesk.check;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import com.opsdesk.DeployStore;

/** Chapter 2: state in a handle the client carries, with a lifetime. Drafts last 2 seconds here. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT, properties = "opsdesk.draft-ttl=2s")
class Ch18Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    static final Pattern HANDLE = Pattern.compile("\\b(rb[-_][A-Za-z0-9_-]+)");

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    static String handle(String text) {
        Matcher m = HANDLE.matcher(text);
        return m.find() ? m.group(1) : null;
    }

    @Test
    void draftHandle() {
        R.task("draft_handle", () -> {
            var m = new Modern(port);
            var handles = new ArrayList<String>();
            String first = "";
            for (int i = 0; i < 3; i++) {
                var r = m.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check draft " + i)).result();
                String text = Modern.text(r);
                if (i == 0) first = text;
                handles.add(handle(text));
            }
            if (handles.contains(null)) {
                R.fail("draft_handle", "draft_rollback should answer with the draft's handle, like rb_...", "Draft rb_...", first);
                return;
            }
            if (!deploys.current("storefront").equals("v302")) {
                R.fail("draft_handle", "a draft must change nothing, but storefront was rolled back.", "v302", deploys.current("storefront"));
                return;
            }
            if (new HashSet<>(handles).size() != 3 || handles.stream().anyMatch(h -> !h.matches("rb_[A-Za-z0-9_-]{22,}"))) {
                R.fail("draft_handle", "handles must be unguessable: \"rb_\" and 16 random bytes from a SecureRandom, base64url without padding "
                        + "(22 characters). A counter (rb-1, rb-2) lets anyone use someone else's draft.", "rb_ and 22 random characters", handles.toString());
                return;
            }
            if (!first.contains("valid until") && !first.contains("Valid until")) {
                R.fail("draft_handle", "say until when the draft can be carried out (\"valid until\" and the time), so the model knows it expires.",
                        "... valid until 2026-...", first);
                return;
            }
            R.pass("draft_handle", "Three drafts, three unguessable handles (like " + handles.get(0) + "), each with an expiry; storefront still runs v302.");
        });
    }

    @Test
    void handleChecks() {
        R.task("handle_checks", () -> {
            var m = new Modern(port);
            var unknown = m.tool("draft_status", Map.of("handle", "rb_doesnotexist")).result();
            if (!unknown.path("isError").asBoolean(false) || !Modern.text(unknown).contains("draft_rollback")) {
                R.fail("handle_checks", "an unknown handle should get Results.error that says how to make a new draft (draft_rollback), not a crash.",
                        "isError, ... draft_rollback", Modern.text(unknown));
                return;
            }
            String h = handle(Modern.text(m.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check expiry")).result()));
            var fresh = m.tool("draft_status", Map.of("handle", String.valueOf(h))).result();
            if (h == null || fresh.path("isError").asBoolean(false) || !Modern.text(fresh).contains("v151")) {
                R.fail("handle_checks", "a fresh draft's status should say what it would do (search from v151 to v150).", "v151 ... v150", Modern.text(fresh));
                return;
            }
            Thread.sleep(2600);
            var old = m.tool("draft_status", Map.of("handle", h)).result();
            if (!old.path("isError").asBoolean(false) || !Modern.text(old).contains("draft_rollback")) {
                R.fail("handle_checks", "drafts last opsdesk.draft-ttl (2 seconds in this check). After that, refuse the handle with Results.error, "
                        + "saying it expired and that draft_rollback makes a new one.", "isError, expired ...", Modern.text(old));
                return;
            }
            R.pass("handle_checks", "Unknown and expired handles are refused with what to do next; a fresh draft says exactly what it would change.");
        });
    }
}
