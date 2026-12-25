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

    /** A handle as it stands in the answer, also with the signs of ordinary base64 (+, / and =) that do not belong there. */
    static final Pattern HANDLE = Pattern.compile("\\brb[-_][A-Za-z0-9_+/=-]+");
    static final Pattern TIME = Pattern.compile("[+-]?\\d{4,10}-\\d\\d-\\d\\dT\\d\\d:\\d\\d(:\\d\\d(\\.\\d+)?)?(Z|[+-]\\d\\d:\\d\\d)");

    /** A time as a person writes it: "until 09:10:31", also with the day in front of it. */
    static final Pattern CLOCK = Pattern.compile("(?<![\\d:T])([01]\\d|2[0-3]):[0-5]\\d:[0-5]\\d(?![\\d:])");

    @LocalServerPort
    int port;

    @Autowired
    DeployStore deploys;

    @Autowired
    DraftStore drafts;

    static String whole(String text) {
        Matcher m = HANDLE.matcher(text);
        return m.find() ? m.group() : null;
    }

    /** The handle without the = signs at its end, if it has any. */
    static String handle(String text) {
        String all = whole(text);
        return all == null ? null : all.replaceAll("=+$", "");
    }

    /** All ISO times in an answer, or else all clock times; a time too far away to read counts as the end of time. */
    static List<Instant> times(String text) {
        var all = new ArrayList<Instant>();
        for (Matcher m = TIME.matcher(text); m.find();) {
            try {
                all.add(OffsetDateTime.parse(m.group()).toInstant());
            } catch (Exception e) {
                all.add(Instant.MAX);
            }
        }
        if (all.isEmpty()) {
            for (Matcher m = CLOCK.matcher(text); m.find();) {        // of today, in UTC or in the time of Bengaluru
                for (var zone : List.of(java.time.ZoneId.of("UTC"), java.time.ZoneId.of("Asia/Kolkata"), java.time.ZoneId.systemDefault())) {
                    all.add(java.time.LocalTime.parse(m.group()).atDate(java.time.LocalDate.now(zone)).atZone(zone).toInstant());
                }
            }
        }
        return all;
    }

    /** Are the handles made with Java's ordinary base64? It writes + and /, but only in about every second handle, so the code is read too. */
    static boolean ordinaryBase64() throws Exception {
        try (var files = Files.walk(Path.of("src/main/java"))) {
            for (Path p : files.filter(f -> f.toString().endsWith(".java")).toList()) {
                String code = Files.readString(p).replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("//.*", " ");
                if (code.contains("rb_") && (code.contains("Base64.getEncoder(") || code.contains("Base64.getMimeEncoder("))) return true;
            }
        }
        return false;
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
            String signs = null;
            for (int i = 0; i < 3; i++) {
                var r = m.tool("draft_rollback", Map.of("service", "STOREFRONT", "reason", "check draft " + i)).result();
                String text = Modern.text(r);
                if (String.valueOf(handle(text)).matches(".*[+/].*")) signs = handle(text);
                if (i == 0) {
                    first = text;
                    answered = Instant.now();
                }
                handles.add(handle(text));
            }
            if (!deploys.current("storefront").equals("v302")) {
                R.fail("draft_handle", "a draft must change nothing, but storefront was rolled back.", "v302", deploys.current("storefront"));
                return;
            }
            if (signs != null || ordinaryBase64()) {
                R.fail("draft_handle", "this is ordinary base64, which also uses the signs + and /. In a web address or a script they mean something else, "
                        + "so the handle breaks there. Base64url uses - and _ instead: Base64.getUrlEncoder().", "only letters, digits, - and _",
                        signs != null ? signs : handles.toString());
                return;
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
            if (handles.stream().anyMatch(h -> h.length() != 25)) {
                String h = handles.stream().filter(x -> x.length() != 25).findFirst().orElseThrow(), code = h.substring(3);
                String what = code.matches("[0-9a-f]{32}") ? "these are the 16 bytes in hexadecimal, 32 characters. "
                        : code.matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}") ? "a UUID is safe, too, and it has 36 characters. "
                        : "this handle has " + code.length() + " characters after rb_. ";
                R.fail("draft_handle", what + "Opsdesk's handles are 16 random bytes in base64url without padding, 22 characters: shorter for people and models that repeat them.",
                        "rb_ and 22 characters", h);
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
            // Any wording will do, as long as the time is there: "valid until ...", "it expires at ...", "carry it out before ...".
            var times = times(first);
            Instant from = asked.plusSeconds(3), to = answered.plusSeconds(6);
            if (times.isEmpty()) {
                R.fail("draft_handle", "say until when the draft can be carried out, with the time, so that the model knows it expires.",
                        "The draft is valid until " + asked.plusSeconds(5).truncatedTo(java.time.temporal.ChronoUnit.SECONDS) + ".", first);
                return;
            }
            if (times.stream().allMatch(t -> t.isBefore(from) || t.isAfter(to))) {
                R.fail("draft_handle", "drafts last opsdesk.draft-ttl (ttl in the class), which is 5 seconds in this check. This draft was made at "
                        + asked.truncatedTo(java.time.temporal.ChronoUnit.SECONDS) + " and says something else.",
                        "valid until about " + asked.plusSeconds(5).truncatedTo(java.time.temporal.ChronoUnit.SECONDS), first);
                return;
            }
            var kept = drafts.find(handles.get(0)).orElse(null);
            if (kept == null) {
                R.fail("draft_handle", "the answer names the draft " + handles.get(0) + ", and nobody can find it: the draft was not saved under this handle (drafts.save).",
                        "a draft in the store", "nothing under " + handles.get(0));
                return;
            }
            if (kept.expiresAt().isBefore(from) || kept.expiresAt().isAfter(to)) {
                R.fail("draft_handle", "the answer says when the draft ends, but the draft itself does not know it: its expiresAt in the store is another time. Give the Draft the same time "
                        + "that the answer names.", times.get(0).toString(), kept.expiresAt().equals(Instant.MAX) ? "Instant.MAX, so never" : kept.expiresAt().toString());
                return;
            }
            if (kept.used()) {
                R.fail("draft_handle", "this draft is marked as used from the start, so nobody could ever carry it out. The last value of a new Draft is false.", "used: false", "used: true");
                return;
            }
            if (kept.expiresAt().getNano() != 0 || Pattern.compile("T\\d\\d:\\d\\d:\\d\\d\\.\\d").matcher(first).find()) {
                R.fail("draft_handle", "the time still has parts of a second. People and models read it more easily without them: truncatedTo(ChronoUnit.SECONDS) cuts them off.",
                        kept.expiresAt().truncatedTo(java.time.temporal.ChronoUnit.SECONDS).toString(), kept.expiresAt().toString());
                return;
            }
            R.pass("draft_handle", "Three drafts, three unguessable handles (like " + handles.get(0) + "), each with an expiry; storefront still runs v302.");
        });
    }

    /** Is this moment named in the text (to the second)? */
    static boolean names(String text, Instant moment) {
        return moment != null && times(text).stream().anyMatch(t -> !t.equals(Instant.MAX) && Duration.between(t, moment).abs().compareTo(Duration.ofSeconds(1)) < 0);
    }

    /** A refusal is an error that points to draft_rollback. Says what is missing, and returns false, when it is not. */
    static boolean refusal(tools.jackson.databind.JsonNode result, String what) {
        String text = Modern.text(result);
        if (!result.path("isError").asBoolean(false)) {
            R.fail("handle_checks", what + " is refused in words only: isError is false, so a client takes the answer for a success. Use Results.error.", "isError true", "isError false: " + text);
            return false;
        }
        if (!text.contains("draft_rollback")) {
            R.fail("handle_checks", what + " is refused, and the answer does not say what to do next. Name the tool that makes a new draft: draft_rollback.", "... draft_rollback", text);
            return false;
        }
        return true;
    }

    @Test
    void handleChecks() {
        R.task("handle_checks", () -> {
            var m = new Modern(port);
            String someone = whole(Modern.text(m.tool("draft_rollback", Map.of("service", "CHECKOUT", "reason", "somebody else's")).result()));
            var unknown = m.tool("draft_status", Map.of("handle", "rb_doesnotexist")).result();
            String none = Modern.text(unknown);
            if (none.contains("No value present") || none.isEmpty()) {
                R.fail("handle_checks", "an unknown handle still crashes the tool (orElseThrow), and a model reads Java's own words. Look whether there is a draft, and answer with a "
                        + "Results.error that says how to make a new one (draft_rollback).", "isError, ... draft_rollback", none.isEmpty() ? unknown.toString() : none);
                return;
            }
            if (!refusal(unknown, "an unknown handle")) return;
            if (someone != null && none.contains(someone)) {
                R.fail("handle_checks", "the answer to an unknown handle names somebody else's draft. A handle works like a key: whoever reads it can use the draft. Say only that this one does not exist.",
                        "no other handle in the answer", none);
                return;
            }
            if (!Words.fiveSeconds(none)) {
                boolean other = Pattern.compile("\\b\\d+[ -]?(s|sec|min|hour)", Pattern.CASE_INSENSITIVE).matcher(none).find();
                R.fail("handle_checks", other ? "in this check drafts last 5 seconds (opsdesk.draft-ttl=5s), and the answer says something else. "
                        + "Take the lifetime from ttl, and give it in seconds when it is shorter than a minute."
                        : "the answer to an unknown handle should also say how long drafts last, so that a model understands where an old draft went. ttl knows it: 5 seconds in this check.",
                        "Drafts last 5 seconds", none);
                return;
            }
            String h = whole(Modern.text(m.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check expiry")).result()));
            var fresh = m.tool("draft_status", Map.of("handle", String.valueOf(h))).result();
            String good = Modern.text(fresh);
            if (h != null && fresh.path("isError").asBoolean(false)) {
                R.fail("handle_checks", "this draft was made a moment ago, and draft_status refuses it already. Are the two times compared the wrong way round? It is over when Instant.now() is after expiresAt.",
                        "v151 ... v150, valid until ...", good);
                return;
            }
            if (h == null || !good.contains("v151") || !good.contains("v150")) {
                R.fail("handle_checks", "a fresh draft's status should say what it would do (search from v151 to v150).", "v151 ... v150", good);
                return;
            }
            Instant end = drafts.find(h).map(DraftStore.Draft::expiresAt).orElse(null);
            if (!names(good, end)) {
                R.fail("handle_checks", "a good draft's status should also say until when the draft is valid: its expiresAt.", "... Valid until " + end, good);
                return;
            }
            if (drafts.find(h).map(DraftStore.Draft::used).orElse(false)) {
                R.fail("handle_checks", "somebody only asked for the status, and now the draft is marked as used. draft_status reads and changes nothing: drafts.use belongs to the rollback of chapter 3.",
                        "used: false", "used: true");
                return;
            }
            String h2 = whole(Modern.text(m.tool("draft_rollback", Map.of("service", "SEARCH", "reason", "check used")).result()));
            drafts.use(h2);
            var used = m.tool("draft_status", Map.of("handle", String.valueOf(h2))).result();
            if (!used.path("isError").asBoolean(false) && Modern.text(used).contains("v151")) {
                R.fail("handle_checks", "this draft was already carried out (used is true), and its status reads as if it were fine. Refuse it with "
                        + "Results.error that says so, and that draft_rollback makes a new one.", "isError, already carried out ...", Modern.text(used));
                return;
            }
            if (!refusal(used, "a draft that was already carried out (used is true)")) return;
            String wish = Words.carriedOut(Modern.text(used)) ? "" : " One thing to look at: Check did not find in your answer about the used draft (\"" + Modern.text(used) + "\") that it was carried out. If it says so in "
                    + "other words, all is well.";
            Thread.sleep(Duration.ofMillis(5300));
            var old = m.tool("draft_status", Map.of("handle", h)).result();
            if (!old.path("isError").asBoolean(false) && Modern.text(old).contains("v151")) {
                R.fail("handle_checks", "drafts last opsdesk.draft-ttl (5 seconds in this check), and after that the status still reads as if the draft were fine. Compare Instant.now() with its "
                        + "expiresAt, and refuse it with Results.error.", "isError, expired ...", Modern.text(old));
                return;
            }
            if (!refusal(old, "a draft whose time is over")) return;
            if (!names(Modern.text(old), end)) {
                R.fail("handle_checks", "the refusal of an expired draft should say when it expired, its expiresAt. Then the model knows that the handle was right and only came too late.",
                        "expired at " + end, Modern.text(old));
                return;
            }
            R.pass("handle_checks", "Unknown, used and expired handles are refused with what to do next; a fresh draft says exactly what it would change." + wish);
        });
    }
}
