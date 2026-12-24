package com.kaveri.assistant;

import java.util.List;
import java.util.Map;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema.CallToolRequest;
import io.modelcontextprotocol.spec.McpSchema.ElicitRequest;
import io.modelcontextprotocol.spec.McpSchema.ElicitResult;
import io.modelcontextprotocol.spec.McpSchema.TextContent;
import org.springframework.ai.mcp.annotation.McpElicitation;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * The "Roll back" button on the assistant's page. A person clicks it; no model takes part. Opsdesk answers the click with a
 * question (chapter 7), and only the person's answer finishes it. One rollback at a time.
 */
@RestController
public class RollbackButton {

    private final McpSyncClient opsdesk;
    private final BlockingQueue<String> page = new LinkedBlockingQueue<>();     // what the page shows next
    private final BlockingQueue<Boolean> person = new LinkedBlockingQueue<>();  // what the person answered
    private volatile boolean clicked;                                           // a person has asked for a rollback
    private volatile boolean waiting;                                           // Opsdesk's question is still open

    public RollbackButton(List<McpSyncClient> clients) {
        this.opsdesk = clients.getFirst();
    }

    /** The click. The page shows what comes first: Opsdesk's question, or its result if it does not ask. */
    @PostMapping("/rollback")
    public String rollback(@RequestParam String service, @RequestParam String reason) throws InterruptedException {
        if (waiting) {
            return "Answer the open question first.";
        }
        page.clear();
        clicked = true;
        Thread.startVirtualThread(() -> page.add(callOpsdesk(service, reason)));
        return page.take();
    }

    /** Opsdesk's question, in the middle of the call: put it on the page, and wait for the person. */
    @McpElicitation(clients = "opsdesk")
    public ElicitResult ask(ElicitRequest question) throws InterruptedException {
        if (!clicked) {  // no person has asked for this: it can only come from the model
            return new ElicitResult(ElicitResult.Action.DECLINE, null);
        }
        clicked = false;
        waiting = true;
        page.add("Opsdesk asks: " + question.message());
        Boolean confirm = person.poll(4, TimeUnit.MINUTES);
        waiting = false;
        if (confirm == null) {  // nobody answered
            return new ElicitResult(ElicitResult.Action.CANCEL, null);
        }
        return new ElicitResult(ElicitResult.Action.ACCEPT, Map.of("confirm", confirm));
    }

    /** The person's answer. The tool call goes on, and the page shows its result. */
    @PostMapping("/answer")
    public String answer(@RequestParam boolean confirm) throws InterruptedException {
        if (!waiting) {
            return "Opsdesk has no open question.";
        }
        person.add(confirm);
        return page.take();
    }

    private String callOpsdesk(String service, String reason) {
        try {
            var result = opsdesk.callTool(CallToolRequest.builder("rollback_deploy")
                    .arguments(Map.of("service", service, "reason", reason)).build());
            return ((TextContent) result.content().getFirst()).text();
        } catch (RuntimeException e) {
            return "No result from Opsdesk: " + e.getMessage();
        } finally {
            clicked = false;
        }
    }
}
