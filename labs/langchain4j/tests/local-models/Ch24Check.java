package com.setu.check;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Local;
import com.sun.net.httpserver.HttpServer;

import dev.langchain4j.model.chat.ChatModel;
import dev.langchain4j.model.openai.OpenAiChatModel;

class Ch24Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    /** A tiny stand-in for Ollama: its own API (/api/chat), and the copy of OpenAI's API that it offers under /v1. */
    static final class FakeOllama implements AutoCloseable {
        final List<String> bodies = new CopyOnWriteArrayList<>();
        final HttpServer server;
        /** The lesson says it: OpenAiChatModel with the address of the copy works too. */
        volatile boolean byTheCopy;

        FakeOllama() throws IOException {
            server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            page("/api/chat", "{\"model\":\"qwen2.5:0.5b\",\"created_at\":\"2026-11-23T10:00:00Z\",\"message\":{\"role\":\"assistant\","
                    + "\"content\":\"A hill railway climbs mountains.\"},\"done\":true,\"done_reason\":\"stop\",\"prompt_eval_count\":12,\"eval_count\":6}");
            page("/v1/chat/completions", "{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion\",\"created\":1795428000,\"model\":\"qwen2.5:0.5b\",\"choices\":[{\"index\":0,"
                    + "\"message\":{\"role\":\"assistant\",\"content\":\"A hill railway climbs mountains.\"},\"finish_reason\":\"stop\"}],"
                    + "\"usage\":{\"prompt_tokens\":12,\"completion_tokens\":6,\"total_tokens\":18}}");
            server.start();
        }

        void page(String path, String answer) {
            server.createContext(path, ex -> {
                if (!ex.getRequestURI().getPath().equals(path)) {   // Ollama has no such page either
                    ex.sendResponseHeaders(404, -1);
                    ex.close();
                    return;
                }
                byTheCopy = path.startsWith("/v1");
                bodies.add(new String(ex.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
                byte[] out = answer.getBytes(StandardCharsets.UTF_8);
                ex.getResponseHeaders().add("Content-Type", "application/json");
                ex.sendResponseHeaders(200, out.length);
                try (OutputStream o = ex.getResponseBody()) { o.write(out); }
            });
        }

        String url() { return "http://127.0.0.1:" + server.getAddress().getPort(); }

        @Override
        public void close() { server.stop(0); }
    }

    @Test
    void ollamaModel() {
        R.task("ollama_model", () -> {
            String remark;
            try (FakeOllama ollama = new FakeOllama()) {
                // Not the model of the lesson's example, so a fixed name shows.
                String name = "gemma3:1b";
                ChatModel model = Local.ollama(ollama.url(), name);
                if (model == null) {
                    R.fail("ollama_model", "Local.ollama returned null. Build an OllamaChatModel with its builder: the address, the model name and the temperature.");
                    return;
                }
                String got;
                try {
                    got = model.chat("What is a hill railway?");
                } catch (RuntimeException e) {
                    R.fail("ollama_model", "The question did not reach Ollama. Give the builder baseUrl exactly as it is, the root of the server: OllamaChatModel adds Ollama's own path, /api/chat, by itself.",
                            "a call to " + ollama.url() + "/api/chat", R.shortError(e));
                    return;
                }
                String asked = ollama.bodies.isEmpty() ? "no request at the server at baseUrl"
                        : tools.jackson.databind.json.JsonMapper.builder().build().readTree(ollama.bodies.get(0)).path("model").asString("no model name");
                if (!name.equals(asked)) {
                    R.fail("ollama_model", "The request did not ask for the model that ollama was given. Use the parameter modelName on the builder, not a fixed name: Setu may move to another model one day.", name, asked);
                    return;
                }
                if (!ollama.bodies.get(0).replace(" ", "").contains("\"temperature\":0.0")) {
                    R.fail("ollama_model", "The model answers, but its temperature is not zero. Set it, so the local model answers steadily.");
                    return;
                }
                if (!"A hill railway climbs mountains.".equals(got)) {
                    R.fail("ollama_model", "chat(...) should return Ollama's answer.", "A hill railway climbs mountains.", String.valueOf(got));
                    return;
                }
                remark = ollama.byTheCopy ? " One thing to know: your model uses the copy of OpenAI's API that Ollama offers under /v1. OllamaChatModel, the class of this chapter, speaks Ollama's own API and has Ollama's own options too." : "";
            }
            R.pass("ollama_model", "Same ChatModel interface, different engine: an open model on your own machine, no key and no bill per token." + remark);
        });
    }

    @Test
    void routingModel() {
        R.task("routing_model", () -> {
            FAKE.reset();
            ChatModel small = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("small-model").build();
            ChatModel large = OpenAiChatModel.builder().baseUrl(FAKE.baseUrl()).apiKey("k").modelName("large-model").build();
            ChatModel routed;
            try {
                routed = Local.routing(small, large);
            } catch (RuntimeException e) {
                R.fail("routing_model", String.valueOf(e.getMessage()).contains("defaultRoute")
                        ? "The two routes are there, but the model also needs a default route: the one that answers when the router cannot decide."
                        : "Local.routing could not build the model.", "a routing model", R.shortError(e));
                return;
            }
            // 120 characters is still short; 121 is long.
            String[] messages = {"Hi!", "x".repeat(200), "x".repeat(120), "x".repeat(121)};
            for (String m : messages) {
                boolean isLong = m.length() > 120;
                String want = isLong ? "large-model" : "small-model";
                String what = m.length() < 10 ? "\"" + m + "\"" : "A message of " + m.length() + " characters";
                String got;
                FAKE.reset();
                try {
                    routed.chat(m);
                    got = FAKE.chat(-1).path("model").asString();
                } catch (RuntimeException e) {
                    R.fail("routing_model", what + " reached no model. The router must return the name of one of your two routes, simple or complex, spelled exactly as in the routes.", want, R.shortError(e));
                    return;
                }
                if (FAKE.chatRequests.size() != 1) {
                    R.fail("routing_model", what + " went to " + FAKE.chatRequests.size() + " models, and you pay for each of them. A router picks one.", "1 call", FAKE.chatRequests.size() + " calls");
                    return;
                }
                if (!want.equals(got)) {
                    R.fail("routing_model", what + " went to the " + got.replace("-", " ") + ". " + (isLong
                            ? "Messages of more than 120 characters should go to the large model."
                            : "Messages of up to 120 characters should go to the small model."), want, got);
                    return;
                }
            }
            // A long system message in front: only the passenger's last message decides.
            FAKE.reset();
            routed.chat(dev.langchain4j.data.message.SystemMessage.from("You are Setu, the help desk of Sahyadri Rail. ".repeat(6)), dev.langchain4j.data.message.UserMessage.from("Hi!"));
            if (!"small-model".equals(FAKE.chat(-1).path("model").asString())) {
                R.fail("routing_model", "With Setu's long instructions in front of it, \"Hi!\" went to the large model. Count only the passenger's last message, as lastLength(...) does, not all messages of the request.", "small-model", "large-model");
                return;
            }
            if (routed instanceof dev.langchain4j.model.chat.router.RoutingChatModel r && !"complex".equals(r.defaultRoute())) {
                R.fail("routing_model", "Both kinds of message reach the right model. But when the router cannot decide, the complex route should answer: make it the default route.",
                        "complex", String.valueOf(r.defaultRoute()));
                return;
            }
            R.pass("routing_model", "One ChatModel that picks the right model per request: cheap for greetings, capable for the hard ones.");
        });
    }
}
