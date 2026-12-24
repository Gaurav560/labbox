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
                R.fail("golden_set", "evals/golden.yaml is not valid YAML (a question with a colon in it needs quotes around it): " + e.getMessage());
                return;
            }
            var all = byName();
            var used = new HashSet<String>();
            var asked = new HashSet<String>();
            for (var c : cases) {
                String error = wrong(c, all);
                if (error != null) {
                    R.fail("golden_set", error);
                    return;
                }
                if (!asked.add(c.question().strip().toLowerCase())) {
                    R.fail("golden_set", "\"" + c.question() + "\" stands in the set twice: that counts one result double, and tells you nothing new.");
                    return;
                }
                used.addAll(c.tools());
            }
            if (cases.size() < 10 || used.size() < 6) {
                R.fail("golden_set", "a useful golden set has at least 10 cases over at least 6 tools.", "10 cases, 6 tools",
                        cases.size() + " cases, " + used.size() + " tools");
                return;
            }
            String forgotten = cases.stream().noneMatch(c -> c.tools().contains("incident_history"))
                    ? "the question about November (or another one about incidents before December), which expects incident_history"
                    : cases.stream().noneMatch(c -> c.question().toLowerCase().contains("coupon") && "CHECKOUT".equalsIgnoreCase(String.valueOf(c.args().get("service"))))
                    ? "the question about the coupons, which expects service: CHECKOUT"
                    : cases.stream().noneMatch(c -> FILES.get(1).equals(c.args().get("name")))
                    ? "the question about card gateway timeouts, which expects name: " + FILES.get(1) : null;
            if (forgotten != null) {
                R.fail("golden_set", "your cases are sound, and one that the second half of the chapter works on is still missing: " + forgotten + ". Without it, your "
                        + "second run cannot show whether the better description helps.");
                return;
            }
            R.pass("golden_set", cases.size() + " cases over " + used.size() + " tools, in engineers' words, every expected tool and argument real.");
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

    @Test
    void betterTools() {
        R.task("better_tools", () -> {
            var all = byName();
            String between = all.get("incidents_between").description();
            if (!between.contains("incident_history") || !DECEMBER.matcher(between).find()) {
                R.fail("better_tools", "incidents_between should say from which day on it has incidents (1 December), and name the tool that has the older ones "
                        + "(incident_history): the model sent \"incidents in November\" to it, and found none.", "... since 1 December ... incident_history ...", between);
                return;
            }
            String covers = String.valueOf(parameters(all.get("search_incidents")).get("service").get("description"));
            String flat = covers.toUpperCase().replaceAll("[ -]", "_");
            var missing = SERVICES.stream().filter(s -> !flat.contains(s)).toList();
            if (!missing.isEmpty() || !flat.contains("COUPON") || !flat.contains("SETTLEMENT")) {
                R.fail("better_tools", "the text of search_incidents's parameter service should say what each of the five services covers (coupons are checkout's, "
                        + "settlements are payments-api's). Not in it yet: " + String.join(", ", java.util.stream.Stream.concat(missing.stream(),
                                java.util.stream.Stream.of("coupons", "settlements").filter(w -> !flat.contains(w.toUpperCase().substring(0, w.length() - 1)))).toList())
                        + ".", "every service, with what it covers", covers);
                return;
            }
            String files = all.get("runbook_file").description();
            var unnamed = FILES.stream().filter(f -> !files.contains(f)).toList();
            if (!unnamed.isEmpty()) {
                R.fail("better_tools", "the description of runbook_file should name every file in the folder runbooks and say what it is about: the model cannot "
                        + "guess names. Not in it yet: " + String.join(", ", unnamed) + ".", "every file name, with its subject", files);
                return;
            }
            R.pass("better_tools", "The three descriptions now carry what the model was missing: the days incidents_between covers, what each "
                    + "service is for, and the runbook files.");
        });
    }
}
