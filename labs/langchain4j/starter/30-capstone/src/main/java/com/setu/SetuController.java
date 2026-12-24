package com.setu;

import java.util.List;
import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import dev.langchain4j.guardrail.InputGuardrailException;
import dev.langchain4j.rag.content.Content;
import dev.langchain4j.service.Result;

/** Setu's web API, with sources, a usage page and a polite refusal. */
@RestController
public class SetuController {

    public record ChatRequest(String passenger, String message) {
    }

    /** The answer, and the rule-book files it came from (empty when no rule was needed). */
    public record ChatReply(String passenger, String answer, List<String> sources) {
    }

    private final SetuAssistant setu;
    private final UsageLog usage;

    public SetuController(SetuAssistant setu, UsageLog usage) {
        this.setu = setu;
        this.usage = usage;
    }

    // TODO (task answer_with_sources): answer POST /chat, as in chapter 18, and add the sources. setu.chat now returns a
    //   Result: the answer, and the pieces of the rule book that retrieval found for it. The reply lists the
    //   file each piece came from (its metadata "file_name"), and each file only once.

    @GetMapping("/usage")
    public Map<String, Integer> usage() {
        return Map.of("calls", usage.calls(), "inputTokens", usage.inputTokens(), "outputTokens", usage.outputTokens());
    }

    /** The input guardrail stopped the question: say why, and never call the model. */
    @ExceptionHandler(InputGuardrailException.class)
    public ResponseEntity<Map<String, String>> refused(InputGuardrailException e) {
        return ResponseEntity.badRequest().body(Map.of("error", QuestionLimit.TOO_LONG));
    }
}
