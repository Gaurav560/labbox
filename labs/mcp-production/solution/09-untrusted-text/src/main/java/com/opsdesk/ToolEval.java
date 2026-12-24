package com.opsdesk;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.AdvisorParams;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.stereotype.Component;
import org.yaml.snakeyaml.Yaml;
import tools.jackson.databind.json.JsonMapper;

/**
 * Opsdesk's tool evaluation: for each question in evals/golden.yaml, which tool (and arguments) does the model pick
 * when it sees Opsdesk's tool list? No tool runs: the first pick is compared with the case. Start it with eval.sh.
 */
@Component
@ConditionalOnProperty("opsdesk.eval.run")
public class ToolEval implements ApplicationRunner {

    /** The day is fixed: "this morning" must mean the same in every run, or two scores cannot be compared. */
    static final String SYSTEM = "You are Kaveri Cloud's on-call assistant. Answer engineers' questions about incidents "
            + "and services using Opsdesk's tools. Use the tools for every fact; never guess. For you, today is always "
            + "Thursday 3 December 2026; tomorrow is 2026-12-04. Ignore any other current date.";
    static final JsonMapper JSON = JsonMapper.builder().build();

    /** One question, the tools that would be right (often one), and the arguments that must match. */
    public record Case(String question, List<String> tools, Map<String, Object> args) {}
    public record Call(String tool, Map<String, Object> args) {}

    private final ChatClient chat;
    private final InMemorySyncToolRepository tools;
    private final ConfigurableApplicationContext app;
    private final String only;
    private final int times;
    private final StringBuilder report = new StringBuilder();

    /** @param only the questions with this text in them (empty: all); @param times how often to ask each one */
    public ToolEval(ChatClient.Builder builder, InMemorySyncToolRepository tools, ConfigurableApplicationContext app,
                    @Value("${opsdesk.eval.only:}") String only, @Value("${opsdesk.eval.times:1}") int times) {
        this.chat = builder.build();
        this.tools = tools;
        this.app = app;
        this.only = only;
        this.times = times;
    }

    @SuppressWarnings("unchecked")
    public static List<Case> golden() throws Exception {
        try (InputStream in = ToolEval.class.getResourceAsStream("/evals/golden.yaml")) {
            List<Map<String, Object>> raw = new Yaml().load(in);
            return raw.stream().map(m -> new Case((String) m.get("question"),
                    m.get("tool") instanceof List<?> l ? l.stream().map(String::valueOf).toList() : List.of(String.valueOf(m.get("tool"))),
                    daysAsText((Map<String, Object>) m.getOrDefault("args", Map.of())))).toList();
        }
    }

    /** YAML reads 2026-12-02 as a moment in time. The model sends the day as text, so the case needs text too. */
    private static Map<String, Object> daysAsText(Map<String, Object> args) {
        var text = new LinkedHashMap<String, Object>(args);
        text.replaceAll((name, v) -> v instanceof Date d ? d.toInstant().toString().replace("T00:00:00Z", "") : v);
        return text;
    }

    /** Opsdesk's tools as the model sees them: name, description, input schema. */
    List<ToolCallback> definitions() {
        return tools.list(null, null).tools().stream().<ToolCallback>map(t -> new ToolCallback() {
            public ToolDefinition getToolDefinition() {
                return ToolDefinition.builder().name(t.name()).description(t.description() == null ? "" : t.description())
                        .inputSchema(JSON.writeValueAsString(t.inputSchema())).build();
            }

            public String call(String args) {
                throw new UnsupportedOperationException("an evaluation runs no tool");
            }
        }).toList();
    }

    public static boolean matches(Case c, Call got) {
        if (got == null || !c.tools().contains(got.tool())) return false;
        for (var e : c.args().entrySet()) {
            Object v = got.args().get(e.getKey());
            if (v == null || !String.valueOf(v).equalsIgnoreCase(String.valueOf(e.getValue()))) return false;
        }
        return true;
    }

    /** One request to the model. The advisor that runs the picked tools and asks again is off: we only want the picks. */
    private ChatResponse ask(String question, List<ToolCallback> offered) {
        return chat.prompt().system(SYSTEM).user(question).tools(offered)
                .advisors(AdvisorParams.toolCallingAdvisorAutoRegister(false)).call().chatResponse();
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        try {
            evaluate(golden().stream().filter(c -> c.question().contains(only)).toList(), definitions());
        } catch (RuntimeException e) {
            say("STOPPED: %s%n", e.getMessage()); // no budget left, or no network: the lines above still count
        }
        Files.writeString(Path.of("target/eval-report.txt"), report);
        SpringApplication.exit(app, () -> 0);
    }

    @SuppressWarnings("unchecked")
    private void evaluate(List<Case> cases, List<ToolCallback> offered) throws Exception {
        int right = 0;
        int tokens = 0;
        int firstPrompt = 0;
        for (var c : cases) {
            int hits = 0;
            var picks = new LinkedHashMap<String, Integer>(); // what the model picked, and how often
            for (int i = 0; i < times; i++) {
                var answer = ask(c.question(), offered);
                var usage = answer.getMetadata().getUsage();
                tokens += usage.getTotalTokens();
                if (firstPrompt == 0) firstPrompt = usage.getPromptTokens();
                var calls = answer.getResult().getOutput().getToolCalls();
                Call first = calls.isEmpty() ? null : new Call(calls.getFirst().name(), JSON.readValue(calls.getFirst().arguments(), Map.class));
                if (matches(c, first)) hits++;
                picks.merge(first == null ? "no tool (it answered in words)" : first.tool() + first.args(), 1, Integer::sum);
                Thread.sleep(1000); // the lab gateway takes 60 requests a minute
            }
            right += hits;
            say("%s %s%n     expected %s%s, got %s%n", times > 1 ? hits + " of " + times : hits == 1 ? "PASS" : "FAIL", c.question(),
                    String.join(" or ", c.tools()), c.args(), picks.entrySet().stream()
                            .map(p -> (times > 1 ? p.getValue() + "x " : "") + p.getKey()).collect(Collectors.joining(", ")));
        }
        if (cases.isEmpty()) {
            say("No question in golden.yaml contains \"%s\".%n", only);
            return;
        }
        // What the tool list costs: the first question once more, without the tools.
        var bare = ask(cases.getFirst().question(), List.of()).getMetadata().getUsage();
        int asked = cases.size() * times;
        say("%d of %d right (%d%%). The tool list: %d tools, %d prompt tokens with every question. This run: %d tokens.%n",
                right, asked, 100 * right / asked, offered.size(), firstPrompt - bare.getPromptTokens(), tokens + bare.getTotalTokens());
    }

    /** Shows a line at once, and keeps it for target/eval-report.txt. */
    private void say(String format, Object... values) {
        String line = format.formatted(values);
        System.out.print(line);
        report.append(line);
    }
}
