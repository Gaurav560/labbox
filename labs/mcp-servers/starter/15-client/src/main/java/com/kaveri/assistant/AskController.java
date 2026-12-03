package com.kaveri.assistant;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** GET /ask?q=...: one question, one answer. */
@RestController
public class AskController {

    private final Assistant assistant;

    public AskController(Assistant assistant) {
        this.assistant = assistant;
    }

    @GetMapping("/ask")
    public String ask(@RequestParam String q) {
        return assistant.ask(q);
    }
}
