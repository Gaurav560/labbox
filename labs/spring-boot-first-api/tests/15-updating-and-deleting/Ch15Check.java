package com.shop.check;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext
class Ch15Check {
    @Autowired
    MockMvc mvc;
    final JsonMapper json = new JsonMapper();

    Map<?, ?> product(long id) throws Exception {
        String body = mvc.perform(get("/products/" + id)).andReturn().getResponse().getContentAsString();
        return body.startsWith("{") ? json.readValue(body, Map.class) : Map.of("GET /products/" + id, "404, no such product");
    }

    /** The status of the answer, or 500 and the reason when the learner's code stopped. */
    private String statusOf(MockHttpServletRequestBuilder request, String body) {
        try {
            return String.valueOf(mvc.perform(request.contentType(MediaType.APPLICATION_JSON).content(body)).andReturn().getResponse().getStatus());
        } catch (Exception e) {
            return "500: " + R.stopped(e);
        }
    }

    /** Does a method answer with /products twice in its path? Then the learner wrote it on the method, too. */
    boolean pathTwice(MockHttpServletRequestBuilder request) throws Exception {
        return mvc.perform(request.contentType(MediaType.APPLICATION_JSON).content("{}")).andReturn().getResponse().getStatus() != 404;
    }

    /** What PUT answers for a product that has just been deleted. */
    private String afterDeleting() throws Exception {
        mvc.perform(delete("/products/3"));
        return statusOf(put("/products/3"), "{\"name\": \"Samosa\", \"pricePaise\": 1800, \"stock\": 60}");
    }

    @Test
    void putProduct() {
        R.task("put_product", () -> {
            MvcResult r = mvc.perform(put("/products/2").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"Fruit custard (large)\", \"pricePaise\": 3500, \"stock\": 20}")).andReturn();
            int code = r.getResponse().getStatus();
            String missing = statusOf(put("/products/99"), "{\"name\": \"Ghost\", \"pricePaise\": 1, \"stock\": 1}");
            if (code == 405 && pathTwice(put("/products/products/2"))) {
                R.fail("put_product", "Your method for PUT answers at /products/products/2: the class adds /products already, so the method needs only the rest of the path.", "PUT /products/2", "PUT /products/products/2");
                return;
            }
            if (code == 405) {
                R.fail("put_product", "PUT /products/2 answers 405: there is no PUT method for that path yet.", "200", "405");
                return;
            }
            Map<?, ?> p = product(2);
            String answer = r.getResponse().getContentAsString();
            boolean created = mvc.perform(get("/products/99")).andReturn().getResponse().getStatus() == 200;
            int nameless = mvc.perform(put("/products/3").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"pricePaise\": 2000, \"stock\": 5}")).andReturn().getResponse().getStatus();
            Object keptName = nameless == 200 ? product(3).get("name") : null;
            if (code == 200 && answer.contains("Fruit custard (large)") && "Fruit custard".equals(p.get("name"))) {
                R.fail("put_product", "The answer to PUT shows the new product, but GET /products/2 afterwards still shows the old one: the new product was not stored. Give it to products.save(...) before you answer.", "GET /products/2 with name Fruit custard (large)", "GET /products/2 with name " + p.get("name"));
            } else if (code != 200 || !"Fruit custard (large)".equals(p.get("name")) || !Integer.valueOf(3500).equals(p.get("pricePaise")) || !Integer.valueOf(20).equals(p.get("stock"))) {
                R.fail("put_product", "PUT /products/2 should replace the product with the body, and GET /products/2 should then show it.", "200, then {name: Fruit custard (large), pricePaise: 3500, stock: 20}", code + ", then " + p);
            } else if (!Integer.valueOf(2).equals(p.get("id"))) {
                R.fail("put_product", "The id must stay the one from the path.", "id 2", "id " + p.get("id"));
            } else if (!answer.equals("{\"id\":2,\"name\":\"Fruit custard (large)\",\"pricePaise\":3500,\"stock\":20}")) {
                R.fail("put_product", "The product is replaced, but the answer to PUT should show the new product, with its id from the path.", "{\"id\":2,\"name\":\"Fruit custard (large)\",\"pricePaise\":3500,\"stock\":20}", answer.isEmpty() ? "an empty answer" : answer);
            } else if (!missing.equals("404")) {
                R.fail("put_product", "PUT on a product that does not exist should answer 404 (and not create it).", "404", missing);
            } else if (created) {
                R.fail("put_product", "PUT /products/99 answers 404, but the product 99 is stored now. Look whether the product exists before you save.", "no product 99", "GET /products/99 answers 200");
            } else if (keptName != null) {
                R.fail("put_product", "A PUT without a name kept the old name. PUT replaces the whole product: take every field from the body, even when it is null. (Keeping old values is PATCH, the next task.)", "\"name\":null", "\"name\":\"" + keptName + "\"");
            } else if (!afterDeleting().equals("404")) {
                R.fail("put_product", "PUT /products/99 answers 404. Then we deleted product 3 and sent PUT /products/3. That must be a 404 as well: ask the repository whether the product is there.", "404 for PUT /products/3", "not 404");
            } else {
                R.pass("put_product", "PUT replaced the whole product, kept the id from the path, and refused an unknown id with 404.");
            }
        });
    }

    @Test
    void patchPrice() {
        R.task("patch_price", () -> {
            MvcResult r = mvc.perform(patch("/products/1").contentType(MediaType.APPLICATION_JSON).content("{\"pricePaise\": 2200}")).andReturn();
            int code = r.getResponse().getStatus();
            String missing = statusOf(patch("/products/99"), "{\"stock\": 5}");
            if (code == 405 && pathTwice(patch("/products/products/1"))) {
                R.fail("patch_price", "Your method for PATCH answers at /products/products/1: the class adds /products already, so the method needs only the rest of the path.", "PATCH /products/1", "PATCH /products/products/1");
                return;
            }
            if (code == 405) {
                R.fail("patch_price", "PATCH /products/1 answers 405: there is no PATCH method for that path yet.", "200", "405");
                return;
            }
            if (code == 400) {
                R.fail("patch_price", "PATCH /products/1 with only a price answers 400. The type of the body has an int in it, and an int cannot be missing. Take the record that this chapter has for PATCH.", "200", "400");
                return;
            }
            Map<?, ?> p = product(1);
            String answer = r.getResponse().getContentAsString();
            mvc.perform(patch("/products/1").contentType(MediaType.APPLICATION_JSON).content("{\"name\": \"Kesar kulfi\"}"));
            mvc.perform(patch("/products/1").contentType(MediaType.APPLICATION_JSON).content("{\"stock\": 0}"));
            Map<?, ?> both = product(1);
            mvc.perform(patch("/products/1").contentType(MediaType.APPLICATION_JSON).content("{\"pricePaise\": 2500, \"stock\": 12}"));
            Map<?, ?> two = product(1);
            if (code == 200 && answer.contains("2200") && !Integer.valueOf(2200).equals(p.get("pricePaise"))) {
                R.fail("patch_price", "The answer to PATCH shows the new price, but GET /products/1 afterwards still shows the old one: the changed product was not stored. Give it to products.save(...) before you answer.", "GET /products/1 with pricePaise 2200", "GET /products/1 with pricePaise " + p.get("pricePaise"));
            } else if (code != 200 || !Integer.valueOf(2200).equals(p.get("pricePaise"))) {
                R.fail("patch_price", "PATCH /products/1 with only a price should change the price.", "pricePaise 2200", code + ", " + p);
            } else if (!"Mango kulfi".equals(p.get("name")) || !Integer.valueOf(40).equals(p.get("stock"))) {
                R.fail("patch_price", "The fields that were not sent must keep their old values: a null in the ProductPatch means keep it.", "{name: Mango kulfi, pricePaise: 2200, stock: 40}", String.valueOf(p));
            } else if (!answer.equals("{\"id\":1,\"name\":\"Mango kulfi\",\"pricePaise\":2200,\"stock\":40}")) {
                R.fail("patch_price", "The product is changed, but the answer to PATCH should show the updated product.", "{\"id\":1,\"name\":\"Mango kulfi\",\"pricePaise\":2200,\"stock\":40}", answer.isEmpty() ? "an empty answer" : answer);
            } else if (!"Kesar kulfi".equals(both.get("name")) || !Integer.valueOf(0).equals(both.get("stock")) || !Integer.valueOf(2200).equals(both.get("pricePaise"))) {
                R.fail("patch_price", "The price works. We then sent two more PATCH requests, first only the name \"Kesar kulfi\", then only the stock 0. Every field that is sent should replace the old value, and 0 is a value too.", "{name: Kesar kulfi, pricePaise: 2200, stock: 0}", String.valueOf(both));
            } else if (!Integer.valueOf(2500).equals(two.get("pricePaise")) || !Integer.valueOf(12).equals(two.get("stock"))) {
                R.fail("patch_price", "Every field works alone. Then we sent two in one PATCH, the price 2500 and the stock 12, and only a part of it arrived. Look at each field on its own: whether one is there says nothing about the next.", "{pricePaise: 2500, stock: 12}", String.valueOf(two));
            } else if (!missing.equals("404")) {
                R.fail("patch_price", "PATCH on a product that does not exist should answer 404.", "404", missing);
            } else {
                R.pass("patch_price", "PATCH changed only what was sent: the price moved, the name and the stock stayed.");
            }
        });
    }
}
