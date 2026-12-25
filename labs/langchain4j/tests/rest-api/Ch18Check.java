package com.setu.check;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import com.setu.SetuAssistant;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

@SpringBootTest
@AutoConfigureMockMvc
class Ch18Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();
    static final JsonMapper JSON = JsonMapper.builder().build();

    @DynamicPropertySource
    static void ai(DynamicPropertyRegistry r) {
        r.add("langchain4j.open-ai.chat-model.base-url", FAKE::baseUrl);
        r.add("langchain4j.open-ai.chat-model.api-key", () -> "check-key");
    }

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Autowired
    ApplicationContext context;

    @Autowired
    MockMvc mvc;

    /** The reply as JSON; null when it is empty or plain text (what an endpoint that returns a String sends). */
    static JsonNode json(String reply) {
        if (reply.isBlank()) return null;
        try {
            return JSON.readTree(reply);
        } catch (JacksonException e) {
            return null;
        }
    }

    @Test
    void aiServiceBean() {
        R.task("ai_service_bean", () -> {
            if (context.getBeanNamesForType(SetuAssistant.class).length == 0) {
                R.fail("ai_service_bean", "The app starts, but it has no SetuAssistant bean: the annotation stands on another class. Put @AiService on the interface SetuAssistant itself.");
                return;
            }
            SetuAssistant setu = context.getBean(SetuAssistant.class);
            FAKE.reset();
            setu.chat("anil", "My name is Anil.");
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("ai_service_bean", "There is a SetuAssistant bean, but it never asked the model: it is a class of your own. Let the starter implement the interface: mark SetuAssistant with @AiService, and take your class away.",
                        "a bean made by LangChain4j", org.springframework.aop.support.AopUtils.getTargetClass(setu).getName());
                return;
            }
            if (FakeOpenAi.texts(FAKE.chat(-1), "system").isEmpty()) {
                R.fail("ai_service_bean", "The bean exists but sent no system message: keep @SystemMessage(fromResource = \"setu-system.txt\") on chat(...).");
                return;
            }
            // The bean has the memory of MemoryConfig: one conversation for each passenger.
            setu.chat("devi", "Hello");
            List<String> devi = FakeOpenAi.texts(FAKE.chat(-1), "user");
            setu.chat("anil", "What is my name?");
            List<String> anil = FakeOpenAi.texts(FAKE.chat(-1), "user");
            if (!devi.equals(List.of("Hello")) || !anil.contains("My name is Anil.")) {
                R.fail("ai_service_bean", "The bean answers, but it does not keep one conversation for each passenger. The interface's method and its annotations, @MemoryId among them, stay as they are in the starter file.",
                        "Devi's request without Anil's message, and Anil's second request with it", "Devi: " + devi + ", Anil: " + anil);
                return;
            }
            R.pass("ai_service_bean", "@AiService: the starter implemented the interface, wired the model and the memory, and made it a bean.");
        });
    }

    @Test
    void chatEndpoint() {
        R.task("chat_endpoint", () -> {
            FAKE.reset();
            FAKE.script = b -> FakeOpenAi.Reply.text("You asked about the Konkan Breeze.");
            org.springframework.mock.web.MockHttpServletResponse res;
            try {
                res = mvc.perform(post("/chat").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"passenger\": \"meera\", \"message\": \"What did I ask?\"}")).andReturn().getResponse();
            } catch (jakarta.servlet.ServletException e) {
                String why = String.valueOf(e.getMessage()).lines().findFirst().orElse("");
                R.fail("chat_endpoint", why.contains("'passenger'")
                        ? "Your method ran, but the passenger was null: Spring did not read the ChatRequest from the JSON. Tell it with @RequestBody in front of the parameter."
                        : "Your method was called and stopped with an error.", "{\"passenger\":\"meera\",\"answer\":\"...\"}", why);
                return;
            }
            if (res.getStatus() == 405) {
                R.fail("chat_endpoint", "POST /chat answered 405: SetuController has a method for /chat, but not for POST. The website sends a body, so map your method with @PostMapping.", "200", "405");
                return;
            }
            if (res.getStatus() == 404) {
                R.fail("chat_endpoint", "POST /chat answered " + res.getStatus() + ": SetuController has no method for it yet. Add one that takes a ChatRequest from the request body, and map it to POST /chat.", "200", String.valueOf(res.getStatus()));
                return;
            }
            if (res.getStatus() != 200) {
                R.fail("chat_endpoint", "POST /chat answered " + res.getStatus() + (res.getStatus() == 400 || res.getStatus() == 415
                        ? ": your method did not accept the JSON body. The ChatRequest parameter must be read from the request body." : "."), "200", String.valueOf(res.getStatus()));
                return;
            }
            JsonNode body = json(res.getContentAsString());
            if (body == null) {
                R.fail("chat_endpoint", res.getContentAsString().isBlank()
                        ? "POST /chat answered with nothing: the reply is empty. Return a ChatReply with the passenger and Setu's answer."
                        : "POST /chat answered with plain text, not with JSON. Return a ChatReply with the passenger and Setu's answer, and Spring turns it into JSON.",
                        "{\"passenger\":\"meera\",\"answer\":\"You asked about the Konkan Breeze.\"}", res.getContentAsString());
                return;
            }
            if (!"meera".equals(body.path("passenger").asString()) || !"You asked about the Konkan Breeze.".equals(body.path("answer").asString())) {
                R.fail("chat_endpoint", "The reply should be a ChatReply with two fields: the passenger from the request, and the answer Setu gave.",
                        "{\"passenger\":\"meera\",\"answer\":\"You asked about the Konkan Breeze.\"}", res.getContentAsString());
                return;
            }
            if (FAKE.chatRequests.isEmpty() || !FakeOpenAi.texts(FAKE.chat(-1), "user").contains("What did I ask?")) {
                List<String> sent = FAKE.chatRequests.isEmpty() ? List.of() : FakeOpenAi.texts(FAKE.chat(-1), "user");
                R.fail("chat_endpoint", sent.contains("meera") ? "Setu got the passenger's name as the message: the two arguments are swapped. The passenger comes first, then the message."
                        : "The endpoint should pass the passenger's message to Setu.", "[What did I ask?]", sent.toString());
                return;
            }
            if (FAKE.chatRequests.size() != 1) {
                R.fail("chat_endpoint", "One message of the passenger went to the model " + FAKE.chatRequests.size() + " times. Every call costs money, and the memory now holds the message twice. Call setu.chat(...) once, and keep its answer in a variable if you need it twice.",
                        "1 call", FAKE.chatRequests.size() + " calls");
                return;
            }
            // Another passenger: Setu must keep the two conversations apart, and the reply names this one.
            String second = mvc.perform(post("/chat").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"passenger\": \"Ravi Kumar\", \"message\": \"And what did I ask?\"}")).andReturn().getResponse().getContentAsString();
            if (!FakeOpenAi.texts(FAKE.chat(-1), "user").equals(java.util.List.of("And what did I ask?"))) {
                R.fail("chat_endpoint", "Ravi's request carried Meera's message, so both share one conversation. Give Setu the passenger from the request as the memory id.",
                        "[And what did I ask?]", FakeOpenAi.texts(FAKE.chat(-1), "user").toString());
                return;
            }
            if (json(second) == null || !"Ravi Kumar".equals(json(second).path("passenger").asString())) {
                R.fail("chat_endpoint", "The reply must name the passenger exactly as the request did.", "{\"passenger\":\"Ravi Kumar\",\"answer\":\"You asked about the Konkan Breeze.\"}", second);
                return;
            }
            R.pass("chat_endpoint", "Setu is a web API: JSON in, JSON out, a conversation per passenger.");
        });
    }
}
