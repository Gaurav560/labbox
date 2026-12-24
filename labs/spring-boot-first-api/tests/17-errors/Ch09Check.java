package com.shop.check;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch09Check {
    @Autowired
    MockMvc mvc;
    final JsonMapper json = new JsonMapper();

    @Test
    void notFoundProblem() {
        R.task("not_found_problem", () -> {
            MvcResult r = mvc.perform(get("/products/99")).andReturn();
            String body = r.getResponse().getContentAsString();
            Map<?, ?> p = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            if (r.getResponse().getStatus() != 404) {
                R.fail("not_found_problem", "GET /products/99 answers " + r.getResponse().getStatus() + ": ProductNotFoundException is not handled yet, so Spring answers 500.", "404", String.valueOf(r.getResponse().getStatus()));
            } else if (!"Product not found".equals(p.get("title")) || !"No product 99".equals(p.get("detail"))) {
                R.fail("not_found_problem", "The 404 should be a ProblemDetail with the title Product not found and the exception's message as detail.", "{\"detail\":\"No product 99\",\"status\":404,\"title\":\"Product not found\"}", body.isEmpty() ? "an empty body" : body);
            } else if (!String.valueOf(r.getResponse().getContentType()).startsWith("application/problem+json")) {
                R.fail("not_found_problem", "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", String.valueOf(r.getResponse().getContentType()));
            } else if (!mvc.perform(get("/products/77")).andReturn().getResponse().getContentAsString().contains("No product 77")) {
                R.fail("not_found_problem", "GET /products/77 should say No product 77. Take the detail from the exception: e.getMessage().", "No product 77", mvc.perform(get("/products/77")).andReturn().getResponse().getContentAsString());
            } else {
                R.pass("not_found_problem", "One @ExceptionHandler, and every endpoint that cannot find a product answers the same clear 404.");
            }
        });
    }

    /** The errors map for a product with a good price and a name of 41 letters. */
    private String longName() throws Exception {
        String body = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\": \"" + "x".repeat(41) + "\", \"pricePaise\": 2000}")).andReturn().getResponse().getContentAsString();
        return body.startsWith("{") ? json.writeValueAsString(json.readValue(body, Map.class).get("errors")) : body;
    }

    @Test
    void validationProblem() {
        R.task("validation_problem", () -> {
            MvcResult r = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"\", \"pricePaise\": -1}")).andReturn();
            String body = r.getResponse().getContentAsString();
            Map<?, ?> p = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            Object errors = p.get("errors");
            if (r.getResponse().getStatus() != 400) {
                R.fail("validation_problem", "An invalid product should still answer 400.", "400", String.valueOf(r.getResponse().getStatus()));
            } else if (!"Invalid request".equals(p.get("title")) || !(errors instanceof Map<?, ?> m) || !m.containsKey("name") || !m.containsKey("pricePaise")) {
                R.fail("validation_problem", "The 400 should be a ProblemDetail titled Invalid request, with an errors map naming each bad field (name and pricePaise).", "{\"status\":400,\"title\":\"Invalid request\",\"errors\":{\"name\":...,\"pricePaise\":...}}", body.isEmpty() ? "an empty body" : body);
            } else if (!"must not be blank".equals(m.get("name")) || !"must be greater than 0".equals(m.get("pricePaise"))) {
                R.fail("validation_problem", "The errors map names the right fields. Next to each name should stand the message of its rule: getDefaultMessage().", "{\"name\":\"must not be blank\",\"pricePaise\":\"must be greater than 0\"}", json.writeValueAsString(m));
            } else if (!String.valueOf(r.getResponse().getContentType()).startsWith("application/problem+json")) {
                R.fail("validation_problem", "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", String.valueOf(r.getResponse().getContentType()));
            } else if (!longName().equals("{\"name\":\"size must be between 0 and 40\"}")) {
                R.fail("validation_problem", "We sent another product: a good price and a name of 41 letters. Then errors should hold only the name, with the message of the rule that failed. Read the fields and the messages from the exception.", "{\"name\":\"size must be between 0 and 40\"}", longName());
            } else {
                R.pass("validation_problem", "A client now sees exactly which fields are wrong and why, in the same format as every other error.");
            }
        });
    }
}
