package com.atlas;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** An agent: it gets a goal and four tools, and the model chooses the steps. Given code for the step "Let the model choose the steps". */
@RestController
public class PlanController {

    private final ChatClient planner;

    public PlanController(ChatClient.Builder builder) {
        ChatClient explainer = builder.clone()
                .defaultSystem(AgentController.DESKS.get(AgentController.Desk.EXHIBITS))
                .build();
        this.planner = builder.clone()
                .defaultSystem("""
                        You plan visits to the Deccan Science Museum in Pune.
                        Take every fact and every price from your tools. Answer in at most four short sentences.
                        """)
                .defaultTools(new VisitTools(explainer))
                .build();
    }

    /** GET /agent/plan?q=... The tools print every step into Terminal 1. */
    @GetMapping("/agent/plan")
    public String plan(@RequestParam String q) {
        System.out.println("QUESTION: " + q);
        return planner.prompt().user(q).call().content();
    }

    /** One planetarium show: when it starts, its title, and the seats that are still free. */
    public record Show(String time, String title, int freeSeats) {}

    static class VisitTools {

        private final ChatClient explainer;

        VisitTools(ChatClient explainer) {
            this.explainer = explainer;
        }

        @Tool(description = "The museum's opening hours on a day of the week.")
        String openingHours(@ToolParam(description = "the day in English, like Saturday") String day) {
            System.out.println("  step: openingHours(" + day + ")");
            return day.equalsIgnoreCase("Monday") ? "Closed on Mondays." : "Open from 10:00 to 18:00, last entry at 17:00.";
        }

        @Tool(description = "The planetarium shows on a day of the week, with their free seats.")
        List<Show> shows(@ToolParam(description = "the day in English, like Saturday") String day) {
            System.out.println("  step: shows(" + day + ")");
            return List.of(new Show("11:00", "Journey to the Moon", 40), new Show("14:00", "The Life of Stars", 0),
                    new Show("16:00", "Black Holes", 12));
        }

        @Tool(description = "The total price in rupees for a group.")
        int price(@ToolParam(description = "visitors from 16 years on") int adults,
                  @ToolParam(description = "children from 5 to 15 years") int children,
                  @ToolParam(description = "true if everybody sees a planetarium show") boolean show) {
            System.out.println("  step: price(" + adults + " adults, " + children + " children, show: " + show + ")");
            return adults * 120 + children * 60 + (show ? (adults + children) * 80 : 0);
        }

        /** A subagent: the explainer has its own rules, and knows only the question that the planner passes on. */
        @Tool(description = "Asks the museum's science explainer a question about science or an exhibit.")
        String explain(@ToolParam(description = "one complete question") String question) {
            System.out.println("  step: explain(" + question + ")");
            return explainer.prompt().user(question).call().content();
        }
    }
}
