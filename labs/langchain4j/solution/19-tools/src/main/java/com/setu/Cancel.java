package com.setu;

import java.util.Scanner;

import dev.langchain4j.memory.chat.MessageWindowChatMemory;
import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.service.AiServices;
import dev.langchain4j.service.Result;
import dev.langchain4j.service.SystemMessage;
import dev.langchain4j.service.tool.policy.PendingToolCall;
import dev.langchain4j.service.tool.policy.ToolApprovalDecision;
import dev.langchain4j.service.tool.policy.ToolApprovalResponse;

/** Chapter 19, a tool that waits for a yes: run with  mvn -q compile exec:java -Dexec.mainClass=com.setu.Cancel */
public class Cancel {

    static final Scanner KEYBOARD = new Scanner(System.in);

    interface CarefulSetu {
        @SystemMessage(fromResource = "setu-system.txt")
        Result<String> chat(String question);

        /** Goes on where chat(...) stopped, with the person's answer. */
        Result<String> resume(ToolApprovalResponse answer);
    }

    public static void main(String[] args) {
        ChatModel model = OpenAiChatModel.builder().baseUrl(System.getenv("OPENAI_BASE_URL"))
                .apiKey(System.getenv("OPENAI_API_KEY")).modelName("ai-chat").temperature(0.0).build();
        BookingTools tools = new BookingTools();
        CarefulSetu setu = AiServices.builder(CarefulSetu.class)
                .chatModel(model)
                .chatMemory(MessageWindowChatMemory.withMaxMessages(20))   // the waiting call is kept in here
                .tools(tools)
                .build();

        String question = args.length > 0 ? String.join(" ", args) : "Please cancel my booking SR-1042.";
        System.out.println("> " + question);
        Result<String> result = setu.chat(question);
        while (result.toolApprovalRequest() != null) {
            result = setu.resume(result.toolApprovalRequest().decide(Cancel::askThePassenger));
        }
        System.out.println(result.content());
        System.out.println("\nbookings now: " + tools.all());
    }

    /** Shows the waiting call to the person at the keyboard. Only a clear "y" means yes. */
    static ToolApprovalDecision askThePassenger(PendingToolCall call) {
        System.out.print("Setu wants to run " + call.toolName() + " " + call.toolArguments() + ". Allow it? [y/n] ");
        System.out.flush();
        String answer = KEYBOARD.hasNextLine() ? KEYBOARD.nextLine().strip() : "";
        return answer.equalsIgnoreCase("y")
                ? ToolApprovalDecision.approve()
                : ToolApprovalDecision.reject("The passenger said no. The booking stays as it is.");
    }
}
