package com.kaveri.assistant;

import java.util.Arrays;
import java.util.List;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** GET /tools: the names of the tools the model may be offered, after the filter. For people, to see what the filter did. */
@RestController
public class ToolsController {

    private final List<ToolCallbackProvider> providers;

    public ToolsController(List<ToolCallbackProvider> providers) {
        this.providers = providers;
    }

    @GetMapping("/tools")
    public String tools() {
        List<String> names = providers.stream().flatMap(p -> Arrays.stream(p.getToolCallbacks()))
                .map(t -> t.getToolDefinition().name()).sorted().toList();
        return names.size() + " tools: " + String.join(", ", names) + "\n";
    }
}
