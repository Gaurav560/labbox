package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import com.opsdesk.DeployStore;
import com.opsdesk.DraftStore;

/** Chapter 2: state in a handle the client carries, with a lifetime. Drafts last 5 seconds here. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT, properties = "opsdesk.draft-ttl=5s")
class Ch18Check {

    static final int PORT = Ports.free();

    /** Opsdesk lets in only its own host names, port included: this check's port. */
    @org.springframework.test.context.DynamicPropertySource
    static void door(org.springframework.test.context.DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
    }

    static final Pattern HANDLE = Pattern.compile("\\b(rb[-_][A-Za-z0-9_-]+)");
    static final Pattern TIME = Pattern.compile("[+-]?\\d{4,10}-\\d\\d-\\d\\dT\\d\\d:\\d\\d(:\\d\\d(\\.\\d+)?)?(Z|[+-]\\d\\d:\\d\\d)");

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    @Autowired
    DraftStore drafts;

    static String handle(String text) {
        Matcher m = HANDLE.matcher(text);
        return m.find() ? m.group(1) : null;
    }

    /** The first ISO time in an answer, null when there is none; a time too far away to read counts as the end of time. */
    static Instant time(String text) {
        Matcher m = TIME.matcher(text);
        if (!m.find()) return null;
        try {
            return OffsetDateTime.parse(m.group()).toInstant();
        } catch (Exception e) {
            return Instant.MAX;
        }
    }

    /** Do two handles have most of their characters in common? Random ones do not; a counter or a clock in 16 bytes does. */
    static boolean alike(String a, String b) {
        int length = Math.min(a.length(), b.length()) - 3, same = 0;
        for (int i = 3; i < length + 3; i++) if (a.charAt(i) == b.charAt(i)) same++;
        return same * 2 > length;
    }

    /** A random number maker that is not meant for secrets, as it stands in the learner's code, or null. */
    static String weakRandom() throws Exception {
        try (var files = Files.walk(Path.of("src/main/java"))) {
            for (Path p : files.filter(f -> f.toString().endsWith(".java")).toList()) {
                String code = Files.readString(p).replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("//.*", " ");
                for (String weak : List.of("new Random(", "new java.util.Random(", "ThreadLocalRandom", "Math.random(")) {
                    if (code.contains(weak)) return weak.replaceAll("^new |\\($", "") + " in " + p.getFileName();
                }
            }
        }
        return null;
    }

    @Test
    void draftHandle() {
        R.task("draft_handle", () -> {
            var m = new Modern(port);
            var handles = new ArrayList<String>();
            String first = "";
            Instant asked = Instant.now();
            Instant answered = asked;
            for (int i = 0; i < 3; i++) {
                var r = m.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check draft " + i)).result();
                String text = Modern.text(r);
                if (i == 0) {
                    first = text;
                    answered = Instant.now();
                }
                handles.add(handle(text));
            }
            if (handles.contains(null)) {
                R.fail("draft_handle", "draft_rollback should answer with the draft's handle, like rb_...", "Draft rb_...", first);
                return;
            }
            if (first.contains(handles.get(0) + "=")) {
                R.fail("draft_handle", "this handle ends with = signs, the padding of base64. Leave them out (withoutPadding()): in a web address or a "
                        + "script they get lost, and then nobody finds the draft.", "rb_ and 22 characters, without =", handles.get(0) + "==");
                return;
            }
            if (!deploys.current("storefront").equals("v302")) {
                R.fail("draft_handle", "a draft must change nothing, but storefront was rolled back.", "v302", deploys.current("storefront"));
                return;
            }
            if (new HashSet<>(handles).size() != 3) {
                R.fail("draft_handle", "three drafts must get three different handles. Take new random bytes for each draft.",
                        "three different handles", handles.toString());
                return;
            }
            if (handles.stream().anyMatch(h -> !h.matches("rb_[A-Za-z0-9_-]{22,}"))) {
                R.fail("draft_handle", "handles must be unguessable: \"rb_\" and 16 random bytes from a SecureRandom, base64url without padding "
                        + "(22 characters). A counter (rb-1, rb-2) lets anyone use someone else's draft.", "rb_ and 22 random characters", handles.toString());
                return;
            }
            if (alike(handles.get(0), handles.get(1)) || alike(handles.get(1), handles.get(2))) {
                R.fail("draft_handle", "these handles are almost the same, so whoever has one can guess the next. A counter or a clock does "
                        + "that. Fill all 16 bytes from a SecureRandom, anew for each draft.", "three handles with nothing in common", handles.toString());
                return;
            }
            String weak = weakRandom();
            if (weak != null) {
                R.fail("draft_handle", "your code uses " + weak + ". Its numbers can be predicted, so its handles can too. Use a SecureRandom.",
                        "SecureRandom", weak);
                return;
            }
            Instant until = time(first);
            if (!first.toLowerCase().contains("valid until") || until == null) {
                R.fail("draft_handle", "say until when the draft can be carried out (\"valid until\" and the time), so the model knows it expires.",
                        "The draft is valid until " + asked.plusSeconds(5).truncatedTo(java.time.temporal.ChronoUnit.SECONDS) + ".", first);
                return;
            }
            if (until.isBefore(asked.plusSeconds(3)) || until.isAfter(answered.plusSeconds(6))) {
                R.fail("draft_handle", "drafts last opsdesk.draft-ttl (ttl in the class), which is 5 seconds in this check. This draft was made at "
                        + asked.truncatedTo(java.time.temporal.ChronoUnit.SECONDS) + " and says something else.",
                        "valid until about " + asked.plusSeconds(5).truncatedTo(java.time.temporal.ChronoUnit.SECONDS), first);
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
            String none = Modern.text(unknown);
            if (!unknown.path("isError").asBoolean(false) || !none.contains("draft_rollback")) {
                R.fail("handle_checks", "an unknown handle should get Results.error that says how to make a new draft (draft_rollback), not a crash.",
                        "isError, ... draft_rollback", none);
                return;
            }
            if (Pattern.compile("\\b(10|0) min", Pattern.CASE_INSENSITIVE).matcher(none).find()) {
                R.fail("handle_checks", "in this check drafts last 5 seconds (opsdesk.draft-ttl=5s), and the answer says something else. "
                        + "Take the lifetime from ttl, and give it in seconds when it is shorter than a minute.", "Drafts last 5 seconds", none);
                return;
            }
            String h = handle(Modern.text(m.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check expiry")).result()));
            var fresh = m.tool("draft_status", Map.of("handle", String.valueOf(h))).result();
            String good = Modern.text(fresh);
            if (h == null || fresh.path("isError").asBoolean(false) || !good.contains("v151") || !good.contains("v150")) {
                R.fail("handle_checks", "a fresh draft's status should say what it would do (search from v151 to v150).", "v151 ... v150", good);
                return;
            }
            if (time(good) == null) {
                R.fail("handle_checks", "a good draft's status should also say until when the draft is valid.", "... Valid until 2026-...", good);
                return;
            }
            String h2 = handle(Modern.text(m.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check used")).result()));
            drafts.use(h2);
            var used = m.tool("draft_status", Map.of("handle", String.valueOf(h2))).result();
            if (!used.path("isError").asBoolean(false) || !Modern.text(used).contains("draft_rollback")) {
                R.fail("handle_checks", "this draft was already carried out (used is true), so it cannot be carried out again. Refuse it with "
                        + "Results.error that says so, and that draft_rollback makes a new one.", "isError, already carried out ...", Modern.text(used));
                return;
            }
            Thread.sleep(Duration.ofMillis(5300));
            var old = m.tool("draft_status", Map.of("handle", h)).result();
            if (!old.path("isError").asBoolean(false) || !Modern.text(old).contains("draft_rollback")) {
                R.fail("handle_checks", "drafts last opsdesk.draft-ttl (5 seconds in this check). After that, refuse the handle with Results.error, "
                        + "saying it expired and that draft_rollback makes a new one.", "isError, expired ...", Modern.text(old));
                return;
            }
            R.pass("handle_checks", "Unknown, used and expired handles are refused with what to do next; a fresh draft says exactly what it would change.");
        });
    }
}
