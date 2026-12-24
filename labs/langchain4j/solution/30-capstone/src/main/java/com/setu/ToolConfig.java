package com.setu;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import dev.langchain4j.service.tool.ToolArgumentsErrorHandler;
import dev.langchain4j.service.tool.ToolExecutionErrorHandler;

/**
 * What the model may read when a tool fails. The message of an exception can carry a path, a query or a password, so only
 * errors written for the model (ToolErrorVisibleToLlm, see RailTools) reach it. Any other error stops the request.
 */
@Configuration
public class ToolConfig {

    /** The model sent arguments that do not fit the tool: tell it what is wrong, so it can try again. */
    @Bean
    ToolArgumentsErrorHandler toolArgumentsErrorHandler() {
        return ToolArgumentsErrorHandler.sendExceptionMessageToLlm();
    }

    @Bean
    ToolExecutionErrorHandler toolExecutionErrorHandler() {
        return ToolExecutionErrorHandler.failInvocationUnlessVisibleToLlm();
    }
}
