package com.opsdesk;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.mcp.modern.InMemorySyncToolRepository;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.definition.ToolDefinition;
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
 * when it sees Opsdesk's tool list? Nothing is run: each tool answers "(not run)". Start with --opsdesk.eval.run=true.
 */
@Component
@ConditionalOnProperty("opsdesk.eval.run")
public class ToolEval implements ApplicationRunner {

    static final String SYSTEM = "You are Kaveri Cloud's on-call assistant. Answer engineers' questions about incidents "
            + "and services using Opsdesk's tools. Use the tools for every fact; never guess.";
    static final JsonMapper JSON = JsonMapper.builder().build();

    /** One question, the tools that would be right (often one), and the arguments that must match. */
    public record Case(String question, List<String> tools, Map<String, Object> args) {}
    public record Call(String tool, Map<String, Object> args) {}

    /** Thrown by a tool when the model picks it: the first pick is all an evaluation needs, so the conversation stops. */
    static final class ToolChosen extends RuntimeException {
        final Call call;

        ToolChosen(Call call) {
            super("tool chosen: " + call.tool(), null, false, false);
            this.call = call;
        }
    }

    private final ChatClient chat;
    private final InMemorySyncToolRepository tools;
    private final ConfigurableApplicationContext app;

    public ToolEval(ChatClient.Builder builder, InMemorySyncToolRepository tools, ConfigurableApplicationContext app) {
        this.chat = builder.build();
        this.tools = tools;
        this.app = app;
    }

    @SuppressWarnings("unchecked")
    public static List<Case> golden() throws Exception {
        try (InputStream in = ToolEval.class.getResourceAsStream("/evals/golden.yaml")) {
            List<Map<String, Object>> raw = new Yaml().load(in);
            return raw.stream().map(m -> new Case((String) m.get("question"),
                    m.get("tool") instanceof List<?> l ? l.stream().map(String::valueOf).toList() : List.of(String.valueOf(m.get("tool"))),
                    (Map<String, Object>) m.getOrDefault("args", Map.of()))).toList();
        }
    }

    /** Opsdesk's tools as the model sees them: name, description, input schema. Calling one only records the call. */
    List<ToolCallback> definitions() {
        var out = new ArrayList<ToolCallback>();
        for (var t : tools.list(null, null).tools()) {
            var def = ToolDefinition.builder().name(t.name()).description(t.description() == null ? "" : t.description())
                    .inputSchema(JSON.writeValueAsString(t.inputSchema())).build();
            out.add(new ToolCallback() {
                public ToolDefinition getToolDefinition() {
                    return def;
                }

                @SuppressWarnings("unchecked")
                public String call(String args) {
                    throw new ToolChosen(new Call(t.name(), JSON.readValue(args, Map.class)));
                }
            });
        }
        return out;
    }

    public static boolean matches(Case c, Call got) {
        if (got == null || !c.tools().contains(got.tool())) return false;
        for (var e : c.args().entrySet()) {
            Object v = got.args().get(e.getKey());
            if (v == null || !String.valueOf(v).equalsIgnoreCase(String.valueOf(e.getValue()))) return false;
        }
        return true;
    }

    @Override
    public void run(ApplicationArguments args) throws Exception {
        var cases = golden();
        var report = new StringBuilder();
        int pass = 0;
        long promptTokens = 0;
        int descChars = tools.list(null, null).tools().stream().mapToInt(t -> t.name().length() + (t.description() == null ? 0 : t.description().length())
                + JSON.writeValueAsString(t.inputSchema()).length()).sum();
        var defs = definitions();
        for (var c : cases) {
            Thread.sleep(3500); // the lab gateway allows 20 model requests a minute: one question every 3.5 seconds
            Call first = null;
            try {
                chat.prompt().system(SYSTEM).user(c.question()).toolCallbacks(defs).call().content();
            } catch (RuntimeException e) {
                for (Throwable t = e; t != null; t = t.getCause()) {
                    if (t instanceof ToolChosen chosen) {
                        first = chosen.call;
                    }
                }
                if (first == null) {
                    throw e;
                }
            }
            boolean ok = matches(c, first);
            if (ok) pass++;
            report.append(ok ? "PASS " : "FAIL ").append(c.question()).append("\n     expected ").append(String.join(" or ", c.tools())).append(c.args())
                    .append(", got ").append(first == null ? "no tool (it answered in words)" : first.tool() + first.args()).append("\n");
        }
        // What the tool list costs: the same short question with and without the tools, from the model's own usage numbers.
        Thread.sleep(3500);
        long without = chat.prompt().system(SYSTEM).user("Say OK.").call().chatResponse().getMetadata().getUsage().getPromptTokens();
        Thread.sleep(3500);
        long with = chat.prompt().system(SYSTEM).user("Say OK.").toolCallbacks(definitions()).call().chatResponse().getMetadata().getUsage().getPromptTokens();
        promptTokens = with - without;
        report.append(String.format("%d of %d right (%d%%). The tool list: %d tools, %d characters, %d prompt tokens on every request.%n",
                pass, cases.size(), 100 * pass / cases.size(), tools.list(null, null).tools().size(), descChars, promptTokens));
        Files.writeString(Path.of("target/eval-report.txt"), report);
        System.err.print(report);
        SpringApplication.exit(app, () -> 0);
    }
}
