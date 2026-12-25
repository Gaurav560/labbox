package com.shop.check;

import java.net.URI;
import java.util.List;
import java.util.Map;

import jakarta.servlet.ServletException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.RequestBuilder;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch07Check {
    @Autowired
    MockMvc mvc;
    final JsonMapper json = new JsonMapper();

    /** What the shop answers. An exception that nobody catches is what a client sees as 500. */
    private record Answer(int status, String location, String body, Throwable thrown) {
        String text() {
            return status + (thrown == null ? "" : ": " + R.stopped(thrown));
        }
    }

    private Answer send(RequestBuilder request) throws Exception {
        try {
            var r = mvc.perform(request).andReturn().getResponse();
            return new Answer(r.getStatus(), r.getHeader("Location"), r.getContentAsString(), null);
        } catch (ServletException e) {
            return new Answer(500, null, "", e.getCause() == null ? e : e.getCause());
        }
    }

    private Answer create(String name, int pricePaise) throws Exception {
        return send(post("/products").contentType(MediaType.APPLICATION_JSON).content("{\"name\": \"" + name + "\", \"pricePaise\": " + pricePaise + "}"));
    }

    private List<?> shelf() throws Exception {
        return json.readValue(send(get("/products")).body(), List.class);
    }

    private static boolean holds(List<?> shelf, String name) {
        return shelf.stream().anyMatch(p -> name.equals(((Map<?, ?>) p).get("name")));
    }

    /** The path of an address that a client can use, whole or only the path; or null. */
    private static String path(String location) {
        try {
            URI address = URI.create(location);
            return address.getScheme() == null || address.getScheme().matches("https?") ? address.getPath() : null;
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    @Test
    void created201() {
        R.task("created_201", () -> {
            String task = "created_201";
            Answer poha = create("Poha", 2200);
            Answer jalebi = create("Jalebi", 1500);
            Map<?, ?> made = poha.body().startsWith("{") ? json.readValue(poha.body(), Map.class) : Map.of();
            if (poha.status() != 201) {
                R.fail(task, "Creating a product should answer 201 Created, not " + poha.status() + ".", "201", poha.text());
                return;
            }
            if (poha.location() == null) {
                R.fail(task, "The status is right. A 201 also needs a Location header with the address of the new product, like /products/4.", "/products/4", "no Location header");
                return;
            }
            String path = path(poha.location());
            if (path == null || !path.matches("/products/[0-9]+")) {
                R.fail(task, poha.location().matches("[^/]+:[0-9]+/.*") ? "A client cannot use this Location: a whole address begins with http://. The path alone is enough: /products/, and the id of the new product."
                        : "The Location should be the address of the new product: /products/, and then its id, like /products/4.", "/products/4", poha.location());
                return;
            }
            if (!(made.get("id") instanceof Integer id) || !"Poha".equals(made.get("name")) || !Integer.valueOf(2200).equals(made.get("pricePaise"))) {
                R.fail(task, "Send the created product in the body too: the one that repository.add(...) gives back, with its id.", "{\"id\":4,\"name\":\"Poha\",\"pricePaise\":2200}", poha.body().isEmpty() ? "an empty body" : poha.body());
                return;
            }
            Answer followed = send(get(path));
            Map<?, ?> second = jalebi.body().startsWith("{") ? json.readValue(jalebi.body(), Map.class) : Map.of();
            if (!path.equals("/products/" + id) || !("/products/" + second.get("id")).equals(path(String.valueOf(jalebi.location())))) {
                R.fail(task, "We created two products. Each Location must end with the id of its own product: read it from the product that repository.add(...) gives back.", "the ids of the new products", poha.location() + " and " + jalebi.location());
            } else if (!holds(List.of(followed.body().startsWith("{") ? json.readValue(followed.body(), Map.class) : Map.of()), "Poha")) {
                R.fail(task, "We followed the Location, as a client does, and the new product was not there. Is it saved with repository.add(...)?", "GET " + path + " shows Poha", followed.status() + " " + followed.body());
            } else {
                R.pass(task, "201 Created plus a Location header: the client knows it worked and where the new product lives.");
            }
        });
    }

    @Test
    void delete204() {
        R.task("delete_204", () -> {
            String task = "delete_204";
            Answer first = send(delete("/products/3"));
            List<?> shelf = shelf();
            Answer again = send(delete("/products/3"));
            if (first.status() == 404 && again.status() == 204) {
                R.fail(task, "The two answers are the wrong way round: the samosa (id 3) was there and was deleted, and that got 404. repository.delete(id) gives back true when it has deleted something.", "204", "404");
            } else if (first.status() == 404) {
                R.fail(task, "Deleting the samosa (id 3), which exists, should answer 204, not 404. If your method calls repository.delete(id) twice, the second call finds nothing: call it once and use its answer.", "204", "404");
            } else if (first.status() != 204) {
                R.fail(task, "Deleting an existing product should answer 204 No Content, not " + first.status() + ".", "204", first.text());
            } else if (holds(shelf, "Samosa") || !holds(shelf, "Mango kulfi") || !holds(shelf, "Fruit custard")) {
                R.fail(task, holds(shelf, "Samosa") ? "DELETE /products/3 answers 204, but the samosa is still in GET /products. Call repository.delete(id), and let its answer decide the status."
                        : "DELETE /products/3 took away more than the samosa. Delete the product with the id from the path, and no other.", "Mango kulfi and Fruit custard, and no Samosa", json.writeValueAsString(shelf));
            } else if (again.status() != 404) {
                R.fail(task, "Deleting it a second time should answer 404: there is nothing to delete.", "404", again.text());
            } else {
                R.pass(task, "204 when it worked, 404 when there was nothing there: the status code alone tells the client what happened.");
            }
        });
    }
}
