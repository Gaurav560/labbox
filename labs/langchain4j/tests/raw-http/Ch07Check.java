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
            String got = Http.send(FAKE.baseUrl(), "lab-key-123", "Which trains do you run?");
            if (FAKE.chatRequests.isEmpty()) {
                R.fail("send_request", FAKE.wrongAddress() == null
                        ? "Http.send did not reach the model: nothing was POSTed to " + FAKE.baseUrl() + "/chat/completions. Build an HttpRequest for that address with your JSON as the body of a POST, and send it with CLIENT."
                        : "A request arrived, but at an address that the server does not have. The address is baseUrl followed by /chat/completions.",
                        FAKE.baseUrl() + "/chat/completions", FAKE.wrongAddress() == null ? "no request" : FAKE.wrongAddress());
                return;
            }
            String auth = FAKE.authorizations.get(FAKE.authorizations.size() - 1);
            if (!"Bearer lab-key-123".equals(auth)) {
                R.fail("send_request", auth.equals("lab-key-123") ? "The key arrived, but the server also needs the word Bearer and a space in front of it."
                        : "The request reached the model, but without the key. It goes in the header Authorization: the word Bearer, a space, and the key.",
                        "Bearer lab-key-123", String.valueOf(auth));
                return;
            }
            String type = FAKE.contentTypes.get(FAKE.contentTypes.size() - 1);
            if (type == null || !type.startsWith("application/json")) {
                R.fail("send_request", "Add the header Content-Type: application/json, so the server knows the body is JSON.", "application/json", String.valueOf(type));
                return;
            }
            String method = FAKE.methods.get(FAKE.methods.size() - 1);
            if (!"POST".equals(method)) {
                R.fail("send_request", "The request arrived as a " + method + ". A builder that is not told a method makes a GET, and a GET brings no body along. Add .POST(...), with the text of body(question) in it.",
                        "POST", method);
                return;
            }
            JsonNode req = FAKE.chat(-1);
            List<String> users = FakeOpenAi.texts(req, "user");
            if (!List.of("Which trains do you run?").equals(users)) {
                R.fail("send_request", "Send body(question) as the request body.", "[Which trains do you run?]", users.toString());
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
            String got = Http.answer(json);
            if (!want.equals(got)) {
                R.fail("read_answer", got != null && got.isEmpty()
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
