package com.shop.check;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch07Check {
    @Autowired
    MockMvc mvc;

    @Test
    void created201() {
        R.task("created_201", () -> {
            MvcResult r = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"Poha\", \"pricePaise\": 2200}")).andReturn();
            int code = r.getResponse().getStatus();
            String location = r.getResponse().getHeader("Location");
            String body = r.getResponse().getContentAsString();
            String next = mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"Jalebi\", \"pricePaise\": 1500}")).andReturn().getResponse().getHeader("Location");
            String shelf = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            Matcher id = Pattern.compile("\"id\":([0-9]+),\"name\":\"Poha\",\"pricePaise\":2200").matcher(body);
            Matcher nextId = Pattern.compile("\"id\":([0-9]+),\"name\":\"Jalebi\"").matcher(shelf);
            if (code != 201) {
                R.fail("created_201", "Creating a product should answer 201 Created, not " + code + ".", "201", String.valueOf(code));
            } else if (location == null || !location.matches(".*/products/[0-9]+$")) {
                R.fail("created_201", "A 201 needs a Location header with the new product's URL, like /products/4.", "/products/4", String.valueOf(location));
            } else if (!id.find()) {
                R.fail("created_201", "Send the created product in the body too.", "{\"id\":4,\"name\":\"Poha\",\"pricePaise\":2200}", body.isEmpty() ? "an empty body" : body);
            } else if (!location.endsWith("/products/" + id.group(1)) || !nextId.find() || !String.valueOf(next).endsWith("/products/" + nextId.group(1))) {
                R.fail("created_201", "We created two products. Each Location must end with the id of its own product: read it from the product that repository.add(...) gives back.", "the ids of the new products", location + " and " + next);
            } else {
                R.pass("created_201", "201 Created plus a Location header: the client knows it worked and where the new product lives.");
            }
        });
    }

    @Test
    void delete204() {
        R.task("delete_204", () -> {
            int first = mvc.perform(delete("/products/3")).andReturn().getResponse().getStatus();
            String shelf = mvc.perform(get("/products")).andReturn().getResponse().getContentAsString();
            int again = mvc.perform(delete("/products/3")).andReturn().getResponse().getStatus();
            if (first == 404) {
                R.fail("delete_204", "Deleting the samosa (id 3), which exists, should answer 204, not 404. If your method calls repository.delete(id) twice, the second call finds nothing: call it once and use its answer.", "204", "404");
            } else if (first != 204) {
                R.fail("delete_204", "Deleting an existing product should answer 204 No Content, not " + first + ".", "204", String.valueOf(first));
            } else if (shelf.contains("Samosa")) {
                R.fail("delete_204", "DELETE /products/3 answers 204, but the samosa is still in GET /products. Call repository.delete(id), and let its answer decide the status.", "no samosa", shelf);
            } else if (again != 404) {
                R.fail("delete_204", "Deleting it a second time should answer 404: there is nothing to delete.", "404", String.valueOf(again));
            } else {
                R.pass("delete_204", "204 when it worked, 404 when there was nothing there: the status code alone tells the client what happened.");
            }
        });
    }
}
