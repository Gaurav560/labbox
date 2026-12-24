package com.setu;

import dev.langchain4j.data.message.UserMessage;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.chat.request.ChatRequest;
import dev.langchain4j.model.chat.response.ChatResponse;
import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.model.openai.OpenAiTokenUsage;

/** How long the model may think before it answers: run with  mvn -q compile exec:java -Dexec.mainClass=com.setu.Effort */
public class Effort {

    static final String TRAINS = "The Ghat Express leaves Pune at 07:15 and runs at 48 km/h. The Monsoon Mail leaves Ratnagiri,"
            + " 294 km away on the same line, at 08:00 and runs towards it at 60 km/h. At what time do they meet?";
    static final String TIME_ONLY = " Answer with the time only, as HH:MM.";

    public static void main(String[] args) {
        System.out.println("> When do the two trains meet?");
        for (String effort : new String[] {"none", "low", "medium"}) {
            ask(effort, TRAINS + TIME_ONLY, 1000);
        }
        System.out.println("> The same question, and the model writes its steps into the answer");
        ask("none", TRAINS + " Write down your steps. The last line is the time only, as HH:MM.", 1000);
        System.out.println("> The Ghat Express leaves Pune at 07:15. When does it leave?");
        for (String effort : new String[] {"none", "medium"}) {
            ask(effort, "The Ghat Express leaves Pune at 07:15. When does it leave?" + TIME_ONLY, 1000);
        }
        System.out.println("> The first question again, with a limit of 50 tokens");
        ask("medium", TRAINS + TIME_ONLY, 50);
    }

    static void ask(String effort, String question, int maxTokens) {
        ChatModel model = OpenAiChatModel.builder().baseUrl(System.getenv("OPENAI_BASE_URL"))
                .apiKey(System.getenv("OPENAI_API_KEY")).modelName("ai-chat")
                .reasoningEffort(effort)   // no temperature beside it: a model that thinks refuses one
                .build();
        long start = System.nanoTime();
        ChatResponse response = model.chat(ChatRequest.builder()
                .messages(UserMessage.from(question)).maxOutputTokens(maxTokens).build());
        double seconds = (System.nanoTime() - start) / 1e9;
        OpenAiTokenUsage usage = (OpenAiTokenUsage) response.tokenUsage();
        String text = response.aiMessage().text();
        String answer = text == null ? "nothing" : text.strip().lines().toList().getLast();
        System.out.printf("  effort %-6s  answer %-7s  %3d tokens out, %3d of them thinking, %.1f s, %s%n", effort, answer,
                usage.outputTokenCount(), usage.outputTokensDetails().reasoningTokens(), seconds, response.finishReason());
    }
}
