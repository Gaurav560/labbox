package com.setu;

import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.guardrail.InputGuardrail;
import dev.langchain4j.guardrail.InputGuardrailResult;

/** Checked before the model is called: an over-long question never reaches it, and costs nothing. */
public class QuestionLimit implements InputGuardrail {

    public static final int MAX = 300;
    public static final String TOO_LONG = "That question is too long for me. Please ask it in at most 300 characters.";

    // TODO (task question_limit): every question passes, however long. Stop a question of more than MAX characters here, with
    //   the message TOO_LONG, so that the model is never called. A question of exactly MAX characters may
    //   still pass.
    @Override
    public InputGuardrailResult validate(UserMessage userMessage) {
        return success();
    }
}
