package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Announcements;
import com.setu.StationDesk;

import dev.langchain4j.model.openai.OpenAiChatModel;
import dev.langchain4j.service.AiServices;
import tools.jackson.databind.JsonNode;

class Ch14Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void promptTemplate() {
        R.task("prompt_template", () -> {
            String want = "Write one short, calm station announcement in English and Marathi: the Monsoon Mail to Karjat "
                    + "is running 10 minutes late. Apologise once.";
            String got = Announcements.delayPrompt("Monsoon Mail", "Karjat", 10);
            if (!want.equals(got)) {
                String hint = got != null && got.contains("{{")
                        ? "Some blanks are still empty: the keys of the map must be exactly train, destination and minutes."
                        : got != null && got.contains("Prompt")
                        ? "That is the description of a Prompt object. Return the prompt's text."
                        : "Fill the template DELAY with a map from each blank's name to its value, and return the text of the result.";
                R.fail("prompt_template", "delayPrompt(\"Monsoon Mail\", \"Karjat\", 10) is not the filled-in template. " + hint, want, String.valueOf(got));
                return;
            }
            String second = Announcements.delayPrompt("Konkan Breeze", "Lonavala", 35);
            if (!want.replace("Monsoon Mail", "Konkan Breeze").replace("Karjat", "Lonavala").replace("10 minutes", "35 minutes").equals(second)) {
                R.fail("prompt_template", "The first announcement is right. For another train, another station and another delay the text must change with them: every blank gets its value from a parameter.",
                        "... the Konkan Breeze to Lonavala is running 35 minutes late ...", String.valueOf(second));
                return;
            }
            R.pass("prompt_template", "One template, any train: the wording stays tested and the same, only the blanks change.");
        });
    }

    @Test
    void templateService() {
        R.task("template_service", () -> {
            FAKE.reset();
            StationDesk desk;
            try {
                desk = AiServices.create(StationDesk.class, OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("ai-chat").build());
                desk.ask("Lonavala", "Where is the cloakroom?");
            } catch (RuntimeException e) {
                R.fail("template_service", "LangChain4j could not use StationDesk.ask: " + R.firstLine(e)
                        + ". The method needs the sentence with its two blanks in a @UserMessage, and each parameter needs a @V with the name of the blank it fills.");
                return;
            }
            JsonNode req = FAKE.chat(-1);
            List<String> user = FakeOpenAi.texts(req, "user");
            String want = "A passenger at Lonavala station asks: Where is the cloakroom?";
            String sent = String.join(" ", user);
            if (sent.contains("{station}") || sent.contains("{question}") || sent.contains("%s")) {
                R.fail("template_service", "The model read the blanks themselves: nothing was filled in. A blank has two braces on each side, with its name between them, like the blanks of DELAY in Announcements.java.", want, user.toString());
                return;
            }
            if (!List.of(want).equals(user)) {
                R.fail("template_service", "The user message should be the filled-in template. Check the @UserMessage text and the names in @V(...).", want, user.toString());
                return;
            }
            if (FakeOpenAi.texts(req, "system").isEmpty()) {
                R.fail("template_service", "The sentence is right, but Setu's instructions are gone. Keep @SystemMessage(fromResource = \"setu-system.txt\") on the method, beside your annotation.", "a system message with setu-system.txt", "none");
                return;
            }
            if (StationDesk.class.getMethod("ask", String.class, String.class).isDefault()) {
                R.fail("template_service", "The sentence is right, but your Java code joined it. Let LangChain4j do it: ask stays a method without a body, and the sentence with its two blanks stands in an annotation on it.");
                return;
            }
            desk.ask("Ratnagiri", "Is there a waiting room?");
            String second = "A passenger at Ratnagiri station asks: Is there a waiting room?";
            user = FakeOpenAi.texts(FAKE.chat(-1), "user");
            if (!List.of(second).equals(user)) {
                R.fail("template_service", "For Lonavala the sentence is right. At another station the same method must send another name: the station needs a blank too, not only the question.", second, user.toString());
                return;
            }
            R.pass("template_service", "The template lives in the annotation, the values come from the method's parameters: a prompt with a type signature.");
        });
    }
}
