package com.shop.check;

import java.util.Map;

import com.shop.product.NewProduct;
import com.shop.product.ProductNotFoundException;
import jakarta.servlet.ServletException;
import jakarta.validation.Valid;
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

    @Test
    void notFoundProblem() {
        R.task("not_found_problem", () -> {
            MockHttpServletResponse r = get("/products/99");
            String body = r.getContentAsString();
            Map<?, ?> p = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            if (r.getStatus() == 500 && (body.isEmpty() || "Internal Server Error".equals(p.get("title")))) {
                R.fail("not_found_problem", "GET /products/99 answers 500: nothing handles ProductNotFoundException yet. ApiErrors needs a method for it, and the annotation above that method tells Spring which exception it handles.", "404", "500");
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
            } else if (!"Invalid request".equals(p.get("title")) || !(errors instanceof Map<?, ?> m) || !m.containsKey("name") || !m.containsKey("pricePaise")) {
                R.fail("validation_problem", "The 400 should be a ProblemDetail titled Invalid request, with an errors map naming each bad field (name and pricePaise).", "{\"status\":400,\"title\":\"Invalid request\",\"errors\":{\"name\":...,\"pricePaise\":...}}", body.isEmpty() ? "Spring's own 400, which does not name the fields" : body);
            } else if (!"must not be blank".equals(m.get("name")) || !"must be greater than 0".equals(m.get("pricePaise"))) {
                R.fail("validation_problem", "The errors map names the right fields. Next to each name should stand the message of its rule: getDefaultMessage().", "{\"name\":\"must not be blank\",\"pricePaise\":\"must be greater than 0\"}", json.writeValueAsString(m));
            } else if (!String.valueOf(r.getResponse().getContentType()).startsWith("application/problem+json")) {
                R.fail("validation_problem", "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", String.valueOf(r.getResponse().getContentType()));
            } else if (!longName().equals("{\"name\":\"size must be between 0 and 40\"}")) {
                R.fail("validation_problem", "We sent another product: a good price and a name of 41 letters. Then errors should hold only the name, with the message of the rule that failed. Read the fields and the messages from the exception.", "{\"name\":\"size must be between 0 and 40\"}", longName());
            } else if (!wish().contains("Invalid request")) {
                R.fail("validation_problem", "POST /products is right. But we added a second controller with a @Valid product, and its 400 has no errors in it. The handler belongs in ApiErrors, which covers every controller. A handler inside a controller covers only that one.", "the errors from both controllers", "the errors from ProductController only");
            } else {
                R.pass("validation_problem", "A client now sees exactly which fields are wrong and why, in the same format as every other error.");
            }
        });
    }
}
