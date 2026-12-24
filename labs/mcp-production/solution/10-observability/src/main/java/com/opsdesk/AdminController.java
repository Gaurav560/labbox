package com.opsdesk;

import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * The platform team's switch for the change stop: POST to start, DELETE to end. Not part of MCP; like every path except
 * the approval pages, it needs an access token (SecurityConfig).
 */
@RestController
public class AdminController {

    private final ChangeStop changeStop;

    public AdminController(ChangeStop changeStop) {
        this.changeStop = changeStop;
    }

    @GetMapping("/admin/change-stop")
    public String status() {
        return changeStop.active() ? "Change stop is ON: changes to production are not offered." : "Change stop is off.";
    }

    @PostMapping("/admin/change-stop")
    public String start() {
        changeStop.start();
        return status();
    }

    @DeleteMapping("/admin/change-stop")
    public String end() {
        changeStop.end();
        return status();
    }
}
