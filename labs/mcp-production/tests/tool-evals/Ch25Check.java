package com.opsdesk.check;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import com.opsdesk.ToolEval;

/** Chapter 8: the golden set is sound, and the descriptions say what the model needed to know. No model is called. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch25Check {

    static final FakeAuth AUTH = new FakeAuth();
    /** Any way to say December: "since 1 December 2026", "from December 1", "2026-12-01", "1.12.2026". */
    static final Pattern DECEMBER = Pattern.compile("(?i)\\bdec(ember)?\\b|2026-12-01|\\b0?1[./]12\\b|\\b12/0?1\\b");
    static final List<String> SERVICES = List.of("CHECKOUT", "PAYMENTS_API", "NOTIFICATIONS", "SEARCH", "STOREFRONT");
    static final List<String> FILES = List.of("payments-api-settlement.md", "checkout-gateway-timeouts.md");

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", AUTH::issuer);
        r.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", AUTH::jwks);
    }

    @AfterAll
    static void stop() {
        AUTH.stop();
    }

    /** Words for the coupon question. */
    static final java.util.regex.Pattern COUPONS = java.util.regex.Pattern.compile("(?i)coupon|voucher|promo|discount");

    @Autowired
    InMemorySyncToolRepository tools;

    Map<String, io.modelcontextprotocol.modern.McpSchema.Tool> byName() {
        var m = new HashMap<String, io.modelcontextprotocol.modern.McpSchema.Tool>();
        for (var t : tools.list(null, null).tools()) m.put(t.name(), t);
        return m;
    }

    @SuppressWarnings("unchecked")
    static Map<String, Map<String, Object>> parameters(io.modelcontextprotocol.modern.McpSchema.Tool t) {
        return (Map<String, Map<String, Object>>) t.inputSchema().getOrDefault("properties", Map.of());
    }

    @Test
    void goldenSet() {
        R.task("golden_set", () -> {
            List<ToolEval.Case> cases;
            try {
                cases = ToolEval.golden();
            } catch (ClassCastException | NullPointerException e) {
                R.fail("golden_set", "evals/golden.yaml must be a list of cases. Each case starts with \"- question:\"; its tool: and args: stand in the lines "
                        + "below, two spaces to the right.");
                return;
            } catch (Exception e) {
                String said = String.valueOf(e.getMessage()), text;
                try (var in = ToolEval.class.getResourceAsStream("/evals/golden.yaml")) {
                    text = in == null ? "" : new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
                }
                String why = said.contains("TAB") ? "in front of a line YAML takes spaces only, never a tab"
                        : text.lines().noneMatch(l -> l.strip().startsWith("- ")) ? "each case starts with a minus sign and a space: - question: ..."
                        : "a question with a colon in it needs quotes around it";
                R.fail("golden_set", "evals/golden.yaml is not valid YAML (" + why + "): " + said);
                return;
            }
            var all = byName();
            var used = new HashSet<String>();
            var asked = new HashSet<String>();
            String twice = null;
            for (var c : cases) {
                String error = wrong(c, all);
                if (error != null) {
                    R.fail("golden_set", error);
                    return;
                }
                if (!asked.add(c.question().strip().toLowerCase())) twice = c.question();
                used.addAll(c.tools());
            }
            if (asked.size() < 10 || used.size() < 6) {
                R.fail("golden_set", "a useful golden set has at least 10 cases over at least 6 tools." + (twice == null ? "" : " \"" + twice + "\" stands in the set twice: that tells you nothing new, so "
                        + "it counts once."), "10 cases, 6 tools", asked.size() + " cases, " + used.size() + " tools");
                return;
            }
            var both = cases.stream().filter(c -> c.tools().contains("incidents_between") && c.question().toLowerCase().matches("(?s).*\\b(nov|november|october|september)\\b.*")).findFirst();
            if (both.isPresent()) {
                R.fail("golden_set", "the case \"" + both.get().question() + "\" accepts incidents_between, and that tool has nothing before 1 December. This is the wrong pick that "
                        + "the chapter is about: with it on the list, the case passes before and after, and you cannot see whether the better description helps.",
                        "tool: incident_history", "tool: " + both.get().tools());
                return;
            }
            var coupons = cases.stream().filter(c -> COUPONS.matcher(c.question()).find()).toList();
            var gateway = cases.stream().filter(c -> c.tools().contains("runbook_file") && c.question().toLowerCase().matches("(?s).*(gateway|card|time.?out).*")).toList();
            String forgotten = null;
            if (cases.stream().noneMatch(c -> c.tools().contains("incident_history"))) {
                forgotten = "the question about November (or another one about incidents before December), which expects incident_history";
            } else if (coupons.stream().noneMatch(c -> "CHECKOUT".equalsIgnoreCase(String.valueOf(c.args().get("service"))))) {
                if (!coupons.isEmpty()) {
                    R.fail("golden_set", "the case \"" + coupons.get(0).question() + "\" cannot show what it is for. The model looked in the wrong service here, and coupons are checkout's (INC-2043): "
                            + "only an expected service: CHECKOUT finds that out.", "args: {service: CHECKOUT}", coupons.get(0).args().isEmpty() ? "no args" : "args: " + coupons.get(0).args());
                    return;
                }
                forgotten = "the question about the coupons, which expects service: CHECKOUT";
            } else if (cases.stream().noneMatch(c -> FILES.get(1).equals(c.args().get("name")))) {
                if (!gateway.isEmpty()) {
                    R.fail("golden_set", "the case \"" + gateway.get(0).question() + "\" cannot show whether the model finds the right file. The folder runbooks has one about card gateway timeouts: "
                            + "expect its name.", "args: {name: " + FILES.get(1) + "}", gateway.get(0).args().isEmpty() ? "no args" : "args: " + gateway.get(0).args());
                    return;
                }
                forgotten = "the question about card gateway timeouts, which expects name: " + FILES.get(1);
            }
            if (forgotten != null) {
                R.fail("golden_set", "your cases are sound, and one that the second half of the chapter works on is still missing: " + forgotten + ". Without it, your "
                        + "second run cannot show whether the better description helps.");
                return;
            }
            R.pass("golden_set", cases.size() + " cases over " + used.size() + " tools, in engineers' words, every expected tool and argument real." + (twice == null ? ""
                    : " One thing to tidy up: \"" + twice + "\" stands in the set twice, so its result counts double."));
        });
    }

    /** What makes a case useless, or null when it is fine. */
    static String wrong(ToolEval.Case c, Map<String, io.modelcontextprotocol.modern.McpSchema.Tool> all) {
        if (c.question() == null || c.question().isBlank()) return "every case needs a question.";
        String the = "the case \"" + c.question() + "\" ";
        for (var t : c.tools()) {
            if (t.equals("null")) return the + "does not say which tool it expects: add a line tool: ...";
            if (!all.containsKey(t)) return the + "expects " + t + ", a tool that Opsdesk does not have. Its tools: " + String.join(", ", all.keySet().stream().sorted().toList()) + ".";
            if (c.question().contains(t)) {
                return "\"" + c.question() + "\" names the tool it expects. Engineers do not know tool names: write the question in their words, or the "
                        + "evaluation measures nothing.";
            }
            for (var arg : c.args().entrySet()) {
                var p = parameters(all.get(t)).get(arg.getKey());
                if (p == null) {
                    return the + "expects the argument " + arg.getKey() + ", but " + t + " has none with this name (it has: "
                            + String.join(", ", parameters(all.get(t)).keySet()) + "). "
                            + (c.tools().size() > 1 ? "With several tools in one case, expect only arguments that all of them have." : "");
                }
                if (p.get("enum") instanceof List<?> values && values.stream().noneMatch(v -> String.valueOf(v).equalsIgnoreCase(String.valueOf(arg.getValue())))) {
                    return the + "expects " + arg.getKey() + ": " + arg.getValue() + ". The model can only send one of " + values + ", so this case would fail every time.";
                }
            }
        }
        return null;
    }

    /** The services whose entries in the text hold this word: the one in the same sentence, or else the nearest name before the word. */
    static List<String> services(String text, String word) {
        var found = new java.util.ArrayList<String>();
        for (String part : text.split("[;.\\n()]")) {
            var here = SERVICES.stream().filter(part::contains).toList();
            if (part.contains(word) && here.size() == 1) found.add(here.get(0));
        }
        for (int at = text.indexOf(word); found.isEmpty() && at >= 0; at = text.indexOf(word, at + 1)) {
            int end = at;
            SERVICES.stream().filter(s -> text.lastIndexOf(s, end) >= 0).max(java.util.Comparator.comparingInt(s -> text.lastIndexOf(s, end))).ifPresent(found::add);
        }
        return found;
    }

    /** Words from the lesson's table, and whose they are. */
    static final Map<String, String> TABLE = Map.of("COUPON", "CHECKOUT", "CART", "CHECKOUT", "SETTL", "PAYMENTS_API", "REFUND", "PAYMENTS_API", "PAYOUT", "PAYMENTS_API",
            "SMS", "NOTIFICATIONS", "EMAIL", "NOTIFICATIONS", "PUSH", "NOTIFICATIONS", "PAGE", "STOREFRONT", "IMAGE", "STOREFRONT");

    /** The next service that the text names behind this word, or null. */
    static String next(String text, String word) {
        int at = text.indexOf(word);
        return SERVICES.stream().filter(s -> at >= 0 && text.indexOf(s, at) >= 0).min(java.util.Comparator.comparingInt(s -> text.indexOf(s, at))).orElse(null);
    }

    /** Does the text name every service behind what it does, "coupons belong to checkout, settlements to payments-api"? That is as good as the other way round. */
    static boolean behind(String text) {
        return TABLE.entrySet().stream().allMatch(w -> !text.contains(w.getKey()) || w.getValue().equals(next(text, w.getKey())));
    }

    @Test
    void betterTools() {
        R.task("better_tools", () -> {
            var all = byName();
            for (String name : List.of("incidents_between", "search_incidents", "runbook_file")) {
                if (!all.containsKey(name)) {
                    R.fail("better_tools", "there is no tool " + name + " any more. Change only the descriptions: clients and your golden set know the tools by their names.", name,
                            String.join(", ", all.keySet().stream().sorted().toList()));
                    return;
                }
            }
            String between = all.get("incidents_between").description();
            if (!between.contains("incident_history") || !DECEMBER.matcher(between).find()) {
                boolean tool = between.contains("incident_history"), day = DECEMBER.matcher(between).find();
                R.fail("better_tools", (tool ? "incidents_between names the tool for older incidents. The day from which on it has incidents itself is missing, or it is another one: it is 1 December."
                        : day ? "incidents_between says from which day on it has incidents, and does not name the tool that has the older ones: that is incident_history."
                        : "incidents_between should say from which day on it has incidents (1 December), and name the tool that has the older ones (incident_history).")
                        + " The model sent \"incidents in November\" to it, and found none.", "... since 1 December ... incident_history ...", between);
                return;
            }
            String covers = String.valueOf(parameters(all.get("search_incidents")).get("service").get("description"));
            String flat = covers.toUpperCase().replaceAll("[ -]", "_");
            var missing = SERVICES.stream().filter(s -> !flat.contains(s)).toList();
            if (!missing.isEmpty() || !flat.contains("COUPON") || !flat.contains("SETTL")) {
                R.fail("better_tools", "the text of search_incidents's parameter service should say what each of the five services covers (coupons are checkout's, "
                        + "settlements are payments-api's). Not in it yet: " + String.join(", ", java.util.stream.Stream.concat(missing.stream(),
                                java.util.stream.Stream.of("coupons", "settlements").filter(w -> !flat.contains(w.toUpperCase().substring(0, 5)))).toList())
                        + ".", "every service, with what it covers", covers);
                return;
            }
            for (var w : Map.of("coupons", "CHECKOUT", "settlements", "PAYMENTS_API").entrySet()) {
                String stem = w.getKey().toUpperCase().substring(0, 5);
                var given = services(flat, stem);
                if (!given.contains(w.getValue()) && !behind(flat)) {
                    String at = given.isEmpty() ? next(flat, stem) : given.get(0);
                    R.fail("better_tools", "the text of the parameter service gives the " + w.getKey() + " to " + at.toLowerCase().replace('_', '-') + ". They belong to "
                            + w.getValue().toLowerCase().replace('_', '-') + ": the lesson's table says what each service does. The model believes every word of this text.",
                            w.getValue().toLowerCase().replace('_', '-') + ": ... " + w.getKey() + " ...", covers);
                    return;
                }
            }
            String files = all.get("runbook_file").description();
            var unnamed = FILES.stream().filter(f -> !files.contains(f)).toList();
            if (!unnamed.isEmpty()) {
                R.fail("better_tools", "the description of runbook_file should name every file in the folder runbooks and say what it is about: the model cannot "
                        + "guess names. Not in it yet: " + String.join(", ", unnamed) + ".", "every file name, with its subject", files);
                return;
            }
            String around = files.toLowerCase();
            for (String f : FILES) around = around.replace(f, " ");
            var silent = new java.util.ArrayList<String>();
            if (!around.matches("(?s).*(card|gateway|time.?out|checkout|does not answer).*")) silent.add(FILES.get(1));
            if (!around.matches("(?s).*(settle|batch|payout|stuck|hang|payments).*")) silent.add(FILES.get(0));
            if (!silent.isEmpty()) {
                R.fail("better_tools", "runbook_file names both files, and not yet what is in " + String.join(" and ", silent) + ". A few words are enough: the first line of the file says it.",
                        "every file name, with its subject", files);
                return;
            }
            R.pass("better_tools", "The three descriptions now carry what the model was missing: the days incidents_between covers, what each "
                    + "service is for, and the runbook files.");
        });
    }
}
