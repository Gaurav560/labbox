package com.opsdesk.check;

import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

/** Lets something go wrong in the Opsdesk that clean_stdout starts: one ERROR line, which must not reach stdout either. */
@Component
@ConditionalOnProperty("check.error-line")
public class ErrorProbe {

    static final String TEXT = "a made-up error, to see where error lines go";

    @EventListener(ApplicationReadyEvent.class)
    void ready() {
        LoggerFactory.getLogger("com.opsdesk.CheckProbe").error(TEXT);
    }
}
