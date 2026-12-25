package com.shop.check;

import java.util.List;
import java.util.Map;

import com.shop.product.NewProduct;
import com.shop.product.ProductNotFoundException;
import jakarta.servlet.ServletException;
import jakarta.validation.Valid;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
@Import(Ch09Check.SecondController.class)
class Ch09Check {
    @Autowired
    MockMvc mvc;
    final JsonMapper json = new JsonMapper();

    /** One more controller that loses products and takes invalid ones: a handler inside ProductController does not cover it. */
    @RestController
    static class SecondController {
        @GetMapping("/check/reviews/{product}")
        String reviews(@PathVariable long product) {
            throw new ProductNotFoundException(product);
        }

        @GetMapping("/check/broken")
        String broken() {
            throw new IllegalStateException("something quite different");
        }

        @PostMapping("/check/wishes")
        String wish(@Valid @RequestBody NewProduct body) {
            return "noted";
        }
    }

    /** GET as a client sees it: an exception that nobody handles is a 500 with nothing useful in it. */
    private MockHttpServletResponse get(String path) throws Exception {
        try {
            return mvc.perform(MockMvcRequestBuilders.get(path)).andReturn().getResponse();
        } catch (ServletException e) {
            if (!(e.getCause() instanceof ProductNotFoundException)) {
                throw e;
            }
            MockHttpServletResponse broken = new MockHttpServletResponse();
            broken.setStatus(500);
            return broken;
        }
    }

    /** Does the handler for missing products answer to an error that has nothing to do with them? */
    private boolean takesEverything() {
        try {
            return mvc.perform(MockMvcRequestBuilders.get("/check/broken")).andReturn().getResponse().getStatus() == 404;
        } catch (Exception e) {
            return false; // nobody handled it: that is right
        }
    }

    @Test
    void notFoundProblem() {
        R.task("not_found_problem", () -> {
            MockHttpServletResponse r = get("/products/99");
            String body = r.getContentAsString();
            Map<?, ?> p = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            if (r.getStatus() == 500 && (body.isEmpty() || "Internal Server Error".equals(p.get("title")))) {
                R.fail("not_found_problem", "GET /products/99 answers 500: nothing handles ProductNotFoundException yet. ApiErrors needs a method for it, and the annotation above that method tells Spring which exception it handles.", "404", "500");
            } else if (r.getStatus() == 200 && body.isEmpty()) {
                R.fail("not_found_problem", "Your handler runs, but it gives nothing back, so the client reads 200 and an empty page. Return the ProblemDetail from the method.", "404", "200 with an empty body");
            } else if (r.getStatus() != 404) {
                R.fail("not_found_problem", "Your handler runs, but a missing product should be a 404 Not Found. Which HttpStatus does the handler give to the problem?", "404", String.valueOf(r.getStatus()));
            } else if (!"Product not found".equals(p.get("title")) || !"No product 99".equals(p.get("detail"))) {
                R.fail("not_found_problem", "The 404 should be a ProblemDetail with the title Product not found and the exception's message as detail.", "{\"detail\":\"No product 99\",\"status\":404,\"title\":\"Product not found\"}", body.isEmpty() ? "an empty body" : body);
            } else if (!String.valueOf(r.getContentType()).startsWith("application/problem+json")) {
                R.fail("not_found_problem", "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", String.valueOf(r.getContentType()));
            } else if (!get("/products/77").getContentAsString().contains("No product 77")) {
                R.fail("not_found_problem", "GET /products/77 should say No product 77. Take the detail from the exception: e.getMessage().", "No product 77", get("/products/77").getContentAsString());
            } else if (!get("/check/reviews/99").getContentAsString().contains("Product not found")) {
                R.fail("not_found_problem", "GET /products/99 is right. But we added a second controller that loses a product too, and its answer is still " + get("/check/reviews/99").getStatus() + ". The handler belongs in ApiErrors, which covers every controller. A handler inside a controller covers only that one.", "404 from both controllers", "404 from ProductController only");
            } else if (takesEverything()) {
                R.fail("not_found_problem", "A missing product gets its 404. But your handler takes every other exception as well: we let a third address fail for another reason, and the client read that a product was not found. Name ProductNotFoundException in the annotation, and nothing wider.", "404 for missing products only", "404 for every error");
            } else {
                R.pass("not_found_problem", "One @ExceptionHandler, and every endpoint that cannot find a product answers the same clear 404.");
            }
        });
    }

    @Autowired
    Validator validator;

    /** What the rules on NewProduct say about the field of this product. The learner may have given a rule words of its own, as chapter 16 shows. */
    private List<String> said(String field, String name, int pricePaise) {
        List<String> all = validator.validate(new NewProduct(name, pricePaise)).stream().filter(v -> v.getPropertyPath().toString().equals(field)).map(v -> v.getMessage()).sorted().toList();
        return all.isEmpty() ? List.of("the message of the rule on " + field) : all;
    }

    /** The errors map for a product with a good price and a name of 41 letters. */
    private String longName() throws Exception {
        String body = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\": \"" + "x".repeat(41) + "\", \"pricePaise\": 2000}")).andReturn().getResponse().getContentAsString();
        return body.startsWith("{") ? json.writeValueAsString(json.readValue(body, Map.class).get("errors")) : body;
    }

    /** Does that map hold the name alone, with the message of the rule about its length? */
    private boolean rightLongName() throws Exception {
        String got = longName();
        return said("name", "x".repeat(41), 2000).stream().anyMatch(text -> got.equals(json.writeValueAsString(Map.of("name", text))));
    }

    /** The answer to a product whose name breaks two rules. */
    private String spaces() throws Exception {
        return mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\": \"" + " ".repeat(41) + "\", \"pricePaise\": 2000}")).andReturn().getResponse().getContentAsString();
    }

    /** What our second controller answers to the same invalid product. */
    private String wish() throws Exception {
        return mvc.perform(post("/check/wishes").contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\": \"\", \"pricePaise\": -1}")).andReturn().getResponse().getContentAsString();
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
            } else if (body.isEmpty()) {
                R.fail("validation_problem", "The status is right, but this 400 is Spring's own, with nothing in it for the client. ApiErrors needs a second method: for the exception that Spring throws when a rule is broken.", "{\"status\":400,\"title\":\"Invalid request\",\"errors\":{\"name\":...,\"pricePaise\":...}}", "Spring's own 400, with an empty body");
            } else if (!"Invalid request".equals(p.get("title"))) {
                R.fail("validation_problem", "The title of the problem should read exactly: Invalid request.", "\"title\":\"Invalid request\"", body);
            } else if (!(errors instanceof Map<?, ?> m)) {
                R.fail("validation_problem", "The problem needs a property with the name errors, and its value is a map: each field, and the message for it.", "\"errors\":{\"name\":...,\"pricePaise\":...}", body);
            } else if (!m.containsKey("name") || !m.containsKey("pricePaise")) {
                R.fail("validation_problem", "Two fields are wrong in this product, the name and the price. The errors map should have both, under the names name and pricePaise.", "{\"name\":...,\"pricePaise\":...}", json.writeValueAsString(m));
            } else if (!said("name", "", -1).contains(m.get("name")) || !said("pricePaise", "", -1).contains(m.get("pricePaise"))) {
                R.fail("validation_problem", "The errors map names the right fields. Next to each name should stand the message of its rule: getDefaultMessage().", "{\"name\":\"" + said("name", "", -1).get(0) + "\",\"pricePaise\":\"" + said("pricePaise", "", -1).get(0) + "\"}", json.writeValueAsString(m));
            } else if (!String.valueOf(r.getResponse().getContentType()).startsWith("application/problem+json")) {
                R.fail("validation_problem", "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", String.valueOf(r.getResponse().getContentType()));
            } else if (!rightLongName()) {
                R.fail("validation_problem", "We sent another product: a good price and a name of 41 letters. Then errors should hold only the name, with the message of the rule that failed. Read the fields and the messages from the exception.", "{\"name\":\"" + said("name", "x".repeat(41), 2000).get(0) + "\"}", longName());
            } else if (!wish().contains("Invalid request")) {
                R.fail("validation_problem", "POST /products is right. But we added a second controller with a @Valid product, and its 400 has no errors in it. The handler belongs in ApiErrors, which covers every controller. A handler inside a controller covers only that one.", "the errors from both controllers", "the errors from ProductController only");
            } else if (!spaces().contains("\"name\":")) {
                R.fail("validation_problem", "We sent a name of 41 spaces. It breaks two rules at once: it is blank, and it is too long. So there are two messages for one field, and your handler did not get over that. A map keeps one value for each key: say which message stays.", "400 with one message for name", spaces().isEmpty() ? "Spring's own 400, with an empty body" : spaces());
            } else {
                R.pass("validation_problem", "A client now sees exactly which fields are wrong and why, in the same format as every other error.");
            }
        });
    }
}
