package com.shop.check;

import java.util.List;
import java.util.Map;

import com.shop.product.ProductRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.core.env.Environment;
import org.springframework.http.MediaType;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch06Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ProductRepository repository;
    @Autowired
    Environment env;
    final JsonMapper json = new JsonMapper();

    /**
     * The chapter also builds a second version of the view, with two settings. The checks ask without a version, like an old
     * client: when that no longer gets version 1, the settings are the reason, and not the learner's methods.
     */
    private boolean oldClientsLeftOut(String task) throws Exception {
        String standard = env.getProperty("spring.mvc.apiversion.default");
        if (standard == null && mvc.perform(get("/products")).andReturn().getResponse().getStatus() == 400) {
            R.fail(task, "Every request that names no version is refused with 400 now, also GET /products. application.properties says in which header a client names its version, but not what a client gets that names none. Add: spring.mvc.apiversion.default=1");
            return true;
        }
        if (standard != null && !standard.matches("v?1(\\.0)*")) {
            R.fail(task, "A client that names no version gets version " + standard + " now, because of spring.mvc.apiversion.default=" + standard + " in application.properties. The clients that name none are the old ones, and they still expect version 1.");
            return true;
        }
        return false;
    }

    /** The cost in the answer. An answer may leave it out (@JsonIgnore, see "Go deeper"): then the cost of the stored product. */
    private Object cost(Map<?, ?> made) {
        return made.containsKey("costPaise") ? made.get("costPaise")
                : repository.findAll().stream().filter(p -> p.id() == ((Number) made.get("id")).longValue()).map(p -> p.costPaise()).findFirst().orElse(null);
    }

    /** What the shop answers to another product. */
    private String second() throws Exception {
        return mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON).content("{\"name\": \"Kachori\", \"pricePaise\": 2200}")).andReturn().getResponse().getContentAsString();
    }

    @Test
    void createProduct() {
        R.task("create_product", () -> {
            if (oldClientsLeftOut("create_product")) {
                return;
            }
            MvcResult r = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"Vada pav\", \"pricePaise\": 2500}")).andReturn();
            int code = r.getResponse().getStatus();
            if (code == 405 || code == 404) {
                R.fail("create_product", "POST /products is not mapped yet (" + code + "). Add a @PostMapping method with a @RequestBody NewProduct parameter.");
                return;
            }
            if (code == 400 && r.getResolvedException() instanceof HttpMessageNotReadableException) {
                R.fail("create_product", "POST /products answers 400 for a good body: Spring read it, but could not make your parameter's type out of it. A client sends a name and a pricePaise, and nothing else. That is what NewProduct is for.", "200 with the stored product", "400");
                return;
            }
            if (code == 400) {
                R.fail("create_product", "POST /products answers 400 for a good body. Most often @RequestBody is missing in front of the NewProduct parameter: then Spring never reads the body.", "200 with the stored product", "400");
                return;
            }
            if (code != 200 && code != 201) {
                R.fail("create_product", "POST /products should answer 200 with the stored product.", "200", String.valueOf(code));
                return;
            }
            if (r.getResponse().getContentAsString().isBlank()) {
                R.fail("create_product", "The product may be stored, but the answer is empty. Return what repository.add(...) gives back.", "{\"id\":4,\"name\":\"Vada pav\",\"pricePaise\":2500,\"costPaise\":0}", "an empty answer");
                return;
            }
            if (r.getResponse().getContentAsString().startsWith("[")) {
                R.fail("create_product", "The answer is a list. A client that sends one product wants to see that one: return what repository.add(...) gives back.", "{\"id\":4,\"name\":\"Vada pav\",\"pricePaise\":2500,\"costPaise\":0}", r.getResponse().getContentAsString());
                return;
            }
            Map<?, ?> made = json.readValue(r.getResponse().getContentAsString(), Map.class);
            String list = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            if (!"Vada pav".equals(made.get("name")) || !Integer.valueOf(2500).equals(made.get("pricePaise"))) {
                R.fail("create_product", "The response should be the stored product, with the name and price you sent.", "{\"name\":\"Vada pav\",\"pricePaise\":2500,...}", r.getResponse().getContentAsString());
            } else if (!list.contains("Vada pav")) {
                R.fail("create_product", "The answer looks right, but the new product is not in GET /products: it was not stored. Give it to repository.add(...), which also chooses its id.");
            } else if (list.split("Vada pav", -1).length != 2) {
                R.fail("create_product", "We sent one product, and GET /products now shows it more than once: repository.add(...) stores something at every call. Call it once, and keep what it gives back in a variable.", "1 Vada pav", (list.split("Vada pav", -1).length - 1) + " Vada pav");
            } else if (!(made.get("id") instanceof Number)) {
                R.fail("create_product", "The product is stored now, but your method does not return the stored product: its answer has no id. Return what repository.add(...) gives back.", "{\"id\":4,\"name\":\"Vada pav\",\"pricePaise\":2500,\"costPaise\":0}", r.getResponse().getContentAsString());
            } else if (!Integer.valueOf(0).equals(cost(made))) {
                R.fail("create_product", "A new product starts with the cost NEW_PRODUCT_COST_PAISE, which is 0; the back office fills it in later.", "\"costPaise\":0", "\"costPaise\":" + cost(made));
            } else if (!second().contains("\"name\":\"Kachori\",\"pricePaise\":2200")) {
                R.fail("create_product", "The Vada pav is right. Then we sent a second product, a Kachori for 2200 paise. The name and the price must come from the body of each request.", "{\"id\":5,\"name\":\"Kachori\",\"pricePaise\":2200,\"costPaise\":0}", second());
            } else {
                R.pass("create_product", "@RequestBody: Jackson read the JSON into a NewProduct record, and the stored product went back as JSON.");
            }
        });
    }

    @Test
    void productView() {
        R.task("product_view", () -> {
            if (oldClientsLeftOut("product_view")) {
                return;
            }
            MvcResult r = mvc.perform(get("/products/1/view")).andReturn();
            String body = r.getResponse().getContentAsString();
            Map<?, ?> v = r.getResponse().getStatus() == 200 ? json.readValue(body, Map.class) : Map.of();
            int missing = mvc.perform(get("/products/99/view")).andReturn().getResponse().getStatus();
            long poha = repository.add("Poha", 2205, 900).id();
            String other = mvc.perform(get("/products/" + poha + "/view")).andReturn().getResponse().getContentAsString();
            String wantOther = "{\"id\":" + poha + ",\"name\":\"Poha\",\"price\":\"Rs 22.05\"}";
            if (v.containsKey("costPaise")) {
                R.fail("product_view", "The view still includes costPaise, the shop's internal cost. Return a ProductView instead of the Product.", "{\"id\":1,\"name\":\"Mango kulfi\",\"price\":\"Rs 20.00\"}", body);
            } else if (!"Rs 20.00".equals(v.get("price")) || !"Mango kulfi".equals(v.get("name"))) {
                R.fail("product_view", "The view should show the name and the price formatted as Rs 20.00.", "{\"id\":1,\"name\":\"Mango kulfi\",\"price\":\"Rs 20.00\"}", body);
            } else if (!wantOther.equals(other)) {
                R.fail("product_view", "We added a poha for 2205 paise: its view should carry its own id and name, and the price Rs 22.05. The paise after the dot come from % 100, always with two digits.", wantOther, other);
            } else if (missing != 404) {
                R.fail("product_view", "An unknown id should still answer 404.", "404", String.valueOf(missing));
            } else {
                R.pass("product_view", "A DTO decides exactly what the API shows: the internal cost never leaves the server.");
            }
        });
    }
}
