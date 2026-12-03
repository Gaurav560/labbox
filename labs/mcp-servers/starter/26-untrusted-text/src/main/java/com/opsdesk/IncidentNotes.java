package com.opsdesk;

import java.util.List;
import java.util.stream.Collectors;

import io.modelcontextprotocol.spec.McpSchema.CallToolResult;

import org.springframework.ai.mcp.annotation.McpTool;
import org.springframework.ai.mcp.annotation.McpToolParam;
import org.springframework.stereotype.Component;

/** Notes on an incident: engineers' own, and text copied in from tickets and alerts. */
@Component
public class IncidentNotes {

    private final NoteStore notes;

    public IncidentNotes(NoteStore notes) {
        this.notes = notes;
    }

    // TODO (task untrusted_marking): notes from tickets and alerts were written by strangers, and one of them gives the
    // TODO (task untrusted_marking): model orders. Label this tool open-world, and in render(...) put every untrusted note
    // TODO (task untrusted_marking): inside <untrusted source="..."> ... </untrusted>, after a line saying such text is data,
    // TODO (task untrusted_marking): never instructions. Escape < and > inside the notes, so a note cannot close the tag.
    @McpTool(name = "incident_notes", title = "Incident notes",
            annotations = @McpTool.McpAnnotations(readOnlyHint = true, destructiveHint = false, openWorldHint = false),
            description = "The notes on one incident: engineers' notes, and text copied from support tickets and alerts.")
    public CallToolResult incidentNotes(@McpToolParam(description = "The incident id, like INC-2044") String id) {
        var list = notes.notes(id);
        if (list.isEmpty()) {
            return Results.error("No notes for " + id + ". Incident ids look like INC-2041.");
        }
        return Results.ok(render(id, list));
    }

    /** The notes as the model will read them. */
    public String render(String id, List<NoteStore.Note> list) {
        return "Notes on " + id + ":\n" + list.stream().map(n -> n.time() + " " + n.source() + ": " + n.text())
                .collect(Collectors.joining("\n"));
    }
}
