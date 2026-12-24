package com.setu;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/** Setu's web API: the railway's website and app call it. */
@RestController
public class SetuController {

    /** What the website sends: who is asking, and the message. */
    public record ChatRequest(String passenger, String message) {
    }

    /** What Setu sends back. */
    public record ChatReply(String passenger, String answer) {
    }

    private final SetuAssistant setu;

    public SetuController(SetuAssistant setu) {
        this.setu = setu;
    }

    // TODO (task chat_endpoint): answer POST /chat. The JSON body is a ChatRequest; the reply is a ChatReply with the
    //   same passenger and Setu's answer to the message.
}
