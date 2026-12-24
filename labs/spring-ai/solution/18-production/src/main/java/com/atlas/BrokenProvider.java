package com.atlas;

import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/** A pretend provider in trouble: every call fails with the status in its address. Given code, only for trying out failures. */
@RestController
public class BrokenProvider {

    private long last;

    @PostMapping("/broken/{status}/v1/chat/completions")
    public ResponseEntity<Map<String, Object>> fail(@PathVariable int status) {
        long now = System.currentTimeMillis();
        System.out.println("  provider: call" + (last == 0 ? "" : ", " + (now - last) + " ms after the last one") + ", answer " + status);
        last = now;
        return ResponseEntity.status(status).body(Map.of("error", Map.of("message", "The pretend provider is in trouble.")));
    }
}
