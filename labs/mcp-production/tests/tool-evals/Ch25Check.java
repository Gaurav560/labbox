package com.opsdesk.check;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import com.opsdesk.ToolEval;

/** Chapter 25: the golden set is sound, and the descriptions say what the model needed to know. No model is called. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch25Check {

    static final FakeAuth AUTH = new FakeAuth();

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

    @Test
    void goldenSet() {
        R.task("golden_set", () -> {
            List<ToolEval.Case> cases;
            try {
                cases = ToolEval.golden();
            } catch (Exception e) {
                R.fail("golden_set", "evals/golden.yaml could not be read: " + e.getMessage());
                return;
            }
            var all = byName();
            var used = new HashSet<String>();
            for (var c : cases) {
                if (c.question() == null || c.question().isBlank()) {
                    R.fail("golden_set", "every case needs a question.");
                    return;
                }
                for (var t : c.tools()) {
                    if (!all.containsKey(t)) {
                        R.fail("golden_set", "the case \"" + c.question() + "\" expects a tool Opsdesk does not have.", "one of " + all.keySet(), t);
                        return;
                    }
                    if (c.question().contains(t)) {
                        R.fail("golden_set", "\"" + c.question() + "\" names the tool it expects. Engineers do not know tool names: write the question in "
                                + "their words, or the eval measures nothing.");
                        return;
                    }
                    used.add(t);
                }
                @SuppressWarnings("unchecked")
                var props = (Map<String, Object>) all.get(c.tools().get(0)).inputSchema().getOrDefault("properties", Map.of());
                for (var k : c.args().keySet()) {
                    if (!props.containsKey(k)) {
                        R.fail("golden_set", "the case \"" + c.question() + "\" expects an argument " + k + ", which " + c.tools().get(0) + " does not have.",
                                props.keySet().toString(), k);
                        return;
                    }
                }
            }
            if (cases.size() < 10 || used.size() < 6) {
                R.fail("golden_set", "a useful golden set has at least 10 cases over at least 6 tools.", "10 cases, 6 tools",
                        cases.size() + " cases, " + used.size() + " tools");
                return;
            }
            R.pass("golden_set", cases.size() + " cases over " + used.size() + " tools, in engineers' words, every expected tool and argument real.");
        });
    }

    @Test
    void betterTools() {
        R.task("better_tools", () -> {
            var all = byName();
            String between = all.get("incidents_between").description();
            if (!between.contains("incident_history") || !between.contains("1 December")) {
                R.fail("better_tools", "incidents_between should say it covers only incidents since 1 December, and point to incident_history "
                        + "for older ones: the model sent \"incidents in November\" to it.", "... since 1 December ... incident_history", between);
                return;
            }
            @SuppressWarnings("unchecked")
            var service = (Map<String, Object>) ((Map<String, Object>) all.get("search_incidents").inputSchema().get("properties")).get("service");
            String sd = String.valueOf(service.get("description")).toLowerCase();
            if (!sd.contains("coupon") || !sd.contains("settlement")) {
                R.fail("better_tools", "search_incidents's service parameter should say what each service covers (coupons are checkout's, settlements "
                        + "payments-api's): the model sent \"the coupon problem\" to storefront.", "CHECKOUT (cart, coupons, ...), PAYMENTS_API (settlements, ...)", sd);
                return;
            }
            String rf = all.get("runbook_file").description();
            if (!rf.contains("payments-api-settlement.md") || !rf.contains("checkout-gateway-timeouts.md")) {
                R.fail("better_tools", "runbook_file should list every runbook file and what it covers: the model cannot guess names.",
                        "payments-api-settlement.md (...), checkout-gateway-timeouts.md (...)", rf);
                return;
            }
            R.pass("better_tools", "The three descriptions now carry what the model was missing: the dates incidents_between covers, what each "
                    + "service is for, and the runbook files.");
        });
    }
}
