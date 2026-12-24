package com.setu;

import com.openai.client.OpenAIClient;
import com.openai.client.okhttp.OpenAIOkHttpClient;
import com.openai.models.chat.completions.ChatCompletion;
import com.openai.models.chat.completions.ChatCompletionCreateParams;

/** The same call with OpenAI's official Java SDK: typed classes instead of hand-written JSON. */
public final class Sdk {

    static final String SYSTEM = "You are Setu, the help desk assistant of Sahyadri Rail, a small hill railway between Pune, Lonavala, Karjat and Ratnagiri. Answer passengers in at most three short sentences.";

    private Sdk() {
    }

    // TODO (task sdk_client): a client that talks to the server at baseUrl, with the key apiKey.
    public static OpenAIClient client(String baseUrl, String apiKey) {
        return null;
    }

    // TODO (task sdk_ask): ask the model "ai-chat": Setu's instructions (SYSTEM) as the system message, then the question
    //   as the user message. Return the text of the first choice, and an empty text ("") when the model
    //   sent no text.
    public static String ask(OpenAIClient client, String question) {
        return "";
    }
}
