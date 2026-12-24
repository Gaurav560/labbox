package com.opsdesk;

import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

/**
 * Asks another system, and does not wait for ever: a time limit for each try, two more tries after growing pauses, and a
 * break when the system stays silent. Only for questions that change nothing, because a question may be asked three times.
 */
public class Patience {

    private static final Logger log = LoggerFactory.getLogger(Patience.class);

    /** The other system did not answer. The message says so, and from when on it is worth asking again. */
    public static class NoAnswer extends RuntimeException {
        NoAnswer(String message) {
            super(message);
        }
    }

    private final String system;
    private final Duration limit;
    private final Duration rest;
    private final ExecutorService threads = Executors.newVirtualThreadPerTaskExecutor();
    /** Two more tries: after about 200 ms, then after about 600 ms. The jitter is a small random part of each pause. */
    private final RetryTemplate tries = new RetryTemplate(RetryPolicy.builder().includes(NoAnswer.class)
            .maxRetries(2).delay(Duration.ofMillis(200)).multiplier(3).jitter(Duration.ofMillis(50)).build());
    private volatile Instant askAgainAt = Instant.MIN;

    public Patience(String system, Duration limit, Duration rest) {
        this.system = system;
        this.limit = limit;
        this.rest = rest;
    }

    /** The answer, or NoAnswer: at once during a break, otherwise after three tries. */
    public <T> T ask(Callable<T> question) {
        if (Instant.now().isBefore(askAgainAt)) {
            throw new NoAnswer(system + " did not answer a moment ago, so it was not asked again. Try again after " + askAgainAt + ".");
        }
        try {
            return tries.invoke(() -> askOnce(question));
        } catch (NoAnswer e) {
            askAgainAt = Instant.now().plus(rest).truncatedTo(ChronoUnit.SECONDS);
            throw new NoAnswer(system + " does not answer: three tries, " + limit.toMillis() + " ms each. Try again after " + askAgainAt + ".");
        }
    }

    /** One try. The question runs on a thread of its own, so that this one can stop waiting. */
    private <T> T askOnce(Callable<T> question) {
        Future<T> answer = threads.submit(question);
        try {
            return answer.get(limit.toMillis(), TimeUnit.MILLISECONDS);
        } catch (TimeoutException e) {
            answer.cancel(true); // nobody waits for this answer any more
            log.warn("{}: no answer within {} ms", system, limit.toMillis());
            throw new NoAnswer("no answer");
        } catch (ExecutionException e) {
            throw e.getCause() instanceof RuntimeException r ? r : new IllegalStateException(e.getCause());
        } catch (InterruptedException e) {
            answer.cancel(true);
            Thread.currentThread().interrupt();
            throw new CancellationException("stopped while waiting for " + system);
        }
    }
}
