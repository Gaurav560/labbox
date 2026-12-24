package com.atlas;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Atlas plans tours and suggests exhibits, as data the website can use, not just text. */
@RestController
public class TourController {

    /** One stop on a tour: which gallery, and for how many minutes. */
    public record Stop(String gallery, int minutes) {}

    /** A tour: a title and its stops, in order. */
    public record TourPlan(String title, List<Stop> stops) {}

    /** Suggested exhibits. A list inside a record: every model, and every strict JSON mode, takes an object. */
    public record Suggestions(List<String> exhibits) {}

    private final ChatClient chat;

    public TourController(ChatClient.Builder builder) {
        this.chat = builder
                .defaultSystem("""
            You are Atlas, the friendly visitor guide of the Deccan Science Museum in Pune.
            Answer in at most three short sentences, in plain, simple words.
            Help only with the museum, its exhibits, and any science topic.
            Decline every other request kindly: say that you are the museum's guide.
            Never invent facts about the museum (hours, prices, exhibits): if you do not know, say so.
            The museum's galleries and their exhibits:
            Space Gallery: planetarium dome, Chandrayaan-3 lander, Mangalyaan orbiter
            Motion Gallery: Foucault pendulum, whispering dishes
            Life Gallery: DNA double helix, Rajasaurus skull
            Light Gallery: camera obscura, prism room
            Energy Gallery: bicycle generator, solar tree
            """)
                .build();
    }

    /** GET /tour?minutes=60 plans a tour that fits in that many minutes. */
    @GetMapping("/tour")
    public TourPlan tour(@RequestParam int minutes) {
        return chat.prompt()
                .user(u -> u.text("Plan a museum tour that takes {minutes} minutes in total.")
                        .param("minutes", minutes))
                .call()
                .entity(TourPlan.class);
    }

    /** GET /suggest?interest=space suggests three exhibit names. */
    @GetMapping("/suggest")
    public List<String> suggest(@RequestParam String interest) {
        return chat.prompt()
                .user(u -> u.text("Suggest three exhibits for a visitor interested in {interest}. Only their names.")
                        .param("interest", interest))
                .call()
                .entity(Suggestions.class)
                .exhibits();
    }
}
