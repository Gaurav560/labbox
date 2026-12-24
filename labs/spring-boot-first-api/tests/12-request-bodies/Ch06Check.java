package com.shop.check;

import java.util.List;
import java.util.Map;

import com.shop.product.ProductRepository;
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
class Ch06Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ProductRepository repository;
    final JsonMapper json = new JsonMapper();

    @Test
    void createProduct() {
        R.task("create_product", () -> {
            MvcResult r = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"Vada pav\", \"pricePaise\": 2500}")).andReturn();
            int code = r.getResponse().getStatus();
            if (code == 405 || code == 404) {
                R.fail("create_product", "POST /products is not mapped yet (" + code + "). Add a @PostMapping method with a @RequestBody NewProduct parameter.");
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
            Map<?, ?> made = json.readValue(r.getResponse().getContentAsString(), Map.class);
            String list = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            if (!"Vada pav".equals(made.get("name")) || !Integer.valueOf(2500).equals(made.get("pricePaise"))) {
                R.fail("create_product", "The response should be the stored product, with the name and price you sent.", "{\"name\":\"Vada pav\",\"pricePaise\":2500,...}", r.getResponse().getContentAsString());
            } else if (!(made.get("id") instanceof Number) || !list.contains("Vada pav")) {
                R.fail("create_product", "The product must be stored with repository.add(...), so it gets an id and appears in GET /products.");
            } else if (!Integer.valueOf(0).equals(made.get("costPaise"))) {
                R.fail("create_product", "A new product starts with the cost NEW_PRODUCT_COST_PAISE, which is 0; the back office fills it in later.", "\"costPaise\":0", "\"costPaise\":" + made.get("costPaise"));
            } else {
                R.pass("create_product", "@RequestBody: Jackson read the JSON into a NewProduct record, and the stored product went back as JSON.");
            }
        });
    }

    @Test
    void productView() {
        R.task("product_view", () -> {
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
