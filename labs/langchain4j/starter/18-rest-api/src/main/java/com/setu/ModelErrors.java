package com.setu;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.client.ResourceAccessException;

import dev.langchain4j.exception.LangChain4jException;

/** What the caller gets when the model does not answer: an honest status and one kind sentence. */
@RestControllerAdvice
public class ModelErrors {

    private static final Logger log = LoggerFactory.getLogger(ModelErrors.class);

    /** The reply instead of an answer. */
    public record Sorry(String message) {
    }

    // LangChain4j's own exceptions, and the one that Spring throws when no connection comes about.
    @ExceptionHandler({LangChain4jException.class, ResourceAccessException.class})
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    public Sorry modelDidNotAnswer(RuntimeException e) {
        log.error("The model did not answer: {}", e.toString());
        return new Sorry("Setu cannot answer at the moment. Please try again in a few minutes.");
    }
}
