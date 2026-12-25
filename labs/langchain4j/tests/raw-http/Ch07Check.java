package com.setu.check;

import java.util.List;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;

import com.setu.Http;

import tools.jackson.databind.JsonNode;

class Ch07Check {

    static final FakeOpenAi FAKE = new FakeOpenAi();

    @AfterAll
    static void stop() { FAKE.stop(); }

    @Test
    void sendRequest() {
        R.task("send_request", () -> {
            FAKE.reset();
            String question = "Is the \"Ghat Express\" late?\nपुणे ते लोणावळा";   // quotes, a line break and Marathi must arrive as they are
            String got = Http.send(FAKE.baseUrl(), "lab-key-123", question);
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("send_request", FAKE.wrongAddress() == null
                        ? "Http.send did not reach the model: nothing was POSTed to " + FAKE.baseUrl() + "/chat/completions. Build an HttpRequest for that address with your JSON as the body of a POST, and send it with CLIENT."
                        : "A request arrived, but at an address that the server does not have. The address is baseUrl followed by /chat/completions.",
                        FAKE.baseUrl() + "/chat/completions", FAKE.wrongAddress() == null ? "no request" : FAKE.wrongAddress());
                return;
            }
            String auth = FAKE.authorizations.get(FAKE.authorizations.size() - 1);
            if (!auth.replaceFirst("^(?i)bearer +", "Bearer ").equals("Bearer lab-key-123")) {   // the word counts in any capitals, as at the gateway
                R.fail("send_request", auth.equals("lab-key-123") ? "The key arrived, but the server also needs the word Bearer and a space in front of it."
                        : auth.contains("lab-key-123") ? "The key arrived, but not in the form that the server reads: the word Bearer, one space, the key, and nothing else."
                        : !auth.equals("null") ? "The header Authorization arrived, but the value of your parameter apiKey is not in it. Join the word Bearer, a space and the variable apiKey with +."
                        : "The request reached the model, but without the key. It goes in the header Authorization: the word Bearer, a space, and the key.",
                        "Bearer lab-key-123", auth.equals("null") ? "no header Authorization" : auth);
                return;
            }
            String type = FAKE.contentTypes.get(FAKE.contentTypes.size() - 1);
            if (type == null || !type.startsWith("application/json")) {
                R.fail("send_request", "Add the header Content-Type: application/json, so the server knows the body is JSON.", "application/json", String.valueOf(type));
                return;
            }
            String method = FAKE.methods.get(FAKE.methods.size() - 1);
            if (!"POST".equals(method)) {
                R.fail("send_request", "The request arrived as a " + method + ". " + (method.equals("GET") ? "A builder that is not told a method makes a GET, and a GET brings no body along. Add .POST(...), with the text of body(question) in it."
                        : "This address takes only a POST: use .POST(...)."),
                        "POST", method);
                return;
            }
            JsonNode req;
            try {
                req = FAKE.chat(-1);
            } catch (tools.jackson.core.JacksonException e) {
                R.fail("send_request", "The body of your request is not JSON. The question has quotes and a line break in it, and in JSON they must be written in another way. The method body(question) does that for you: send its text as the body.",
                        Http.body(question), FAKE.lastChat());
                return;
            }
            List<String> users = FakeOpenAi.texts(req, "user");
            if (!List.of(question).equals(users)) {
                R.fail("send_request", "Send body(question) as the request body.", List.of(question).toString(), users.toString());
                return;
            }
            if (!"ai-chat".equals(req.path("model").asString()) || FakeOpenAi.texts(req, "system").isEmpty()) {
                R.fail("send_request", "The question arrived, but the body is not the one that body(question) makes: it needs the model ai-chat and Setu's instructions as a system message too.", Http.body(question), FAKE.lastChat());
                return;
            }
            if (FAKE.chatRequests.size() != 1) {
                R.fail("send_request", "One question went to the server " + FAKE.chatRequests.size() + " times, and every call costs money. Send the request once, and keep the response in a variable if you need it twice.", "1 request", FAKE.chatRequests.size() + " requests");
                return;
            }
            if (got == null || !got.contains("Hello from the fake model.")) {
                R.fail("send_request", "Http.send must return the response body (the JSON the server sent back) as a String: .body() of the HttpResponse.",
                        "the response JSON", String.valueOf(got));
                return;
            }
            // Java's plain client offers a change to HTTP/2 on http:// addresses. This server ignores the offer, the real gateway refuses it.
            if (FAKE.upgrades.get(FAKE.upgrades.size() - 1) != null) {
                R.fail("send_request", "The request is right, but the client that sent it also offers the server a change to HTTP/2, and the gateway answers this with \"Invalid HTTP request received.\" Send your request with CLIENT, as the starter file has it: it asks for HTTP/1.1.",
                        "HTTP/1.1, from CLIENT", "an offer to change to HTTP/2 (Upgrade: " + FAKE.upgrades.get(FAKE.upgrades.size() - 1) + ")");
                return;
            }
            R.pass("send_request", "One POST, two headers, a JSON body: that is all a call to a language model is.");
        });
    }

    @Test
    void readAnswer() {
        R.task("read_answer", () -> {
            String json = "{\"id\":\"x\",\"choices\":[{\"index\":0,\"message\":{\"role\":\"assistant\",\"content\":\"We run three trains: the \\\"Ghat Express\\\",\\nthe Konkan Breeze and the Monsoon Mail.\"},\"finish_reason\":\"stop\"}],\"usage\":{\"prompt_tokens\":10}}";
            String want = "We run three trains: the \"Ghat Express\",\nthe Konkan Breeze and the Monsoon Mail.";
            String[] result = new String[1];
            String screen = R.printed(() -> result[0] = Http.answer(json));
            String got = result[0];
            if (!want.equals(got)) {
                R.fail("read_answer", screen.contains(want) ? "Your method prints the right text. Return it: whoever calls answer gets only what comes after return."
                        : got != null && got.isEmpty()
                        ? "Http.answer returned an empty text. choices is a list, so you must first take its first element; a wrong name anywhere on the way also gives an empty text, without an error."
                        : got != null && got.startsWith("\"") ? "That is the JSON form of the text, with its quotes and \\n. Take the value as a String instead (asString)."
                        : "Http.answer did not return the answer's text. Read the JSON into a tree, then walk down: the first of choices, its message, its content.",
                        want, String.valueOf(got));
                return;
            }
            R.pass("read_answer", "You read the answer straight out of the JSON, quotes and line breaks intact. Next chapter, a library does it for you.");
        });
    }
}
