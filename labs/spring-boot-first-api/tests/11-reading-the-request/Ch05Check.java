package com.shop.check;

import java.util.List;
import java.util.Map;

import com.shop.product.Product;
import com.shop.product.ProductRepository;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.web.bind.MissingPathVariableException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch05Check {
    @Autowired
    MockMvc mvc;
    @MockitoSpyBean
    ProductRepository repository;
    final JsonMapper json = new JsonMapper();

    private List<String> names(String url) throws Exception {
        MvcResult r = mvc.perform(get(url)).andReturn();
        if (r.getResponse().getStatus() != 200) {
            return null;
        }
        String body = r.getResponse().getContentAsString();
        List<Object> list = body.startsWith("[") ? json.readValue(body, new TypeReference<>() {}) : List.of(body);
        return list.stream().map(m -> m instanceof Map<?, ?> product ? String.valueOf(product.get("name")) : "only the text \"" + m + "\"").toList();
    }

    /** Why GET /products/search without parameters does not answer 200. */
    private static String whyNoSearch(MvcResult r) {
        int code = r.getResponse().getStatus();
        if (r.getResolvedException() instanceof MissingPathVariableException) {
            return "GET /products/search is not mapped yet."; // the method for /products/{id} took it
        }
        if (r.getResolvedException() instanceof MissingServletRequestParameterException e) {
            return "GET /products/search without parameters answers 400, because " + e.getParameterName() + " is missing. Both parameters are optional here, and a @RequestParam is required until you say something else.";
        }
        // "search" itself is what /products/{id} takes for an id: then there is no method for the search yet.
        if (r.getResolvedException() instanceof MethodArgumentTypeMismatchException e && !"search".equals(e.getValue())) {
            return "GET /products/search without parameters answers 400, because Spring cannot put \"" + e.getValue() + "\" into the parameter " + e.getName() + ".";
        }
        return code == 404 || code == 400 ? "GET /products/search is not mapped yet." : "GET /products/search answers " + code + ". It should answer 200 with every product.";
    }

    private static List<String> wantSix(boolean byPrice) {
        return byPrice ? List.of("Papad", "Samosa", "Mango kulfi", "Fruit custard", "Paneer roll", "Thali")
                : List.of("Fruit custard", "Mango kulfi", "Paneer roll", "Papad", "Samosa", "Thali");
    }

    /** The names for this address when the repository holds two more products. (Code that never calls findAll() is not tried.) */
    private List<String> withSix(String url) throws Exception {
        List<Product> six = new java.util.ArrayList<>(List.copyOf(repository.findAll()));
        six.add(new Product(5, "Thali", 12000));
        six.add(new Product(6, "Papad", 900));
        Mockito.clearInvocations(repository);
        Mockito.doReturn(List.copyOf(six)).when(repository).findAll();
        try {
            List<String> found = names(url);
            boolean asked = Mockito.mockingDetails(repository).getInvocations().stream().anyMatch(i -> i.getMethod().getName().equals("findAll"));
            return asked ? found : wantSix(url.contains("sort=price"));
        } finally {
            Mockito.reset(repository);
        }
    }

    @Test
    void productById() {
        R.task("product_by_id", () -> {
            MvcResult first;
            try {
                first = mvc.perform(get("/products/3")).andReturn();
            } catch (Exception e) {
                if (String.valueOf(NestedExceptionUtils.getMostSpecificCause(e).getMessage()).contains("declared as a primitive type")) {
                    R.fail("product_by_id", "GET /products/3 stops with an error, because Spring does not know where the parameter comes from. It stands in the path, so it needs @PathVariable.", "200", "500");
                    return;
                }
                throw e;
            }
            var one = first.getResponse();
            boolean readsTheList = Mockito.mockingDetails(repository).getInvocations().stream().anyMatch(i -> i.getMethod().getName().equals("findAll"));
            int missing;
            try {
                missing = mvc.perform(get("/products/99")).andReturn().getResponse().getStatus();
            } catch (Exception e) { // nobody turned it into an answer: a client sees 500
                R.fail("product_by_id", "GET /products/3 is right. An unknown id, 99, should answer 404, but " + R.stopped(e) + ". When there is no such product, throw a ResponseStatusException with HttpStatus.NOT_FOUND.", "404", "500");
                return;
            }
            int words = mvc.perform(get("/products/abc")).andReturn().getResponse().getStatus();
            String samosa = "{\"id\":3,\"name\":\"Samosa\",\"pricePaise\":1800}";
            if (first.getResolvedException() instanceof MissingPathVariableException e) {
                R.fail("product_by_id", "GET /products/3 answers 500, because Spring finds no " + e.getVariableName() + " in the path. The placeholder in the mapping and the parameter need the same name.", "200 " + samosa, "500");
                return;
            }
            if (one.getContentAsString().startsWith("[")) {
                R.fail("product_by_id", "GET /products/3 answers with a list that has one product in it. The address names one product, so give back the product itself.", "200 " + samosa, "200 " + one.getContentAsString());
                return;
            }
            if (one.getStatus() != 200 || !samosa.equals(one.getContentAsString())) {
                R.fail("product_by_id", "GET /products/3 should return the Samosa as JSON.", "200 " + samosa, (one.getStatus() + " " + one.getContentAsString()).trim());
                return;
            }
            if (missing != 404) {
                R.fail("product_by_id", "An unknown id should answer 404, not " + missing + ". Throw a ResponseStatusException with HttpStatus.NOT_FOUND.", "404", String.valueOf(missing));
                return;
            }
            if (words != 400) {
                R.fail("product_by_id", "GET /products/abc should answer 400, because abc is not a number. Declare the parameter as long: then Spring refuses the text by itself, before your method runs.", "400", String.valueOf(words));
                return;
            }
            String other = "Dahi vada";
            if (readsTheList) { // the same controller, with two other products in the repository
                Mockito.doReturn(List.of(new Product(12, "Jalebi", 1500), new Product(7, "Dahi vada", 2500))).when(repository).findAll();
                var seven = mvc.perform(get("/products/7")).andReturn().getResponse();
                other = seven.getStatus() == 200 && seven.getContentAsString().contains("Dahi vada") ? other : (seven.getStatus() + " " + seven.getContentAsString()).trim();
            }
            if (!other.equals("Dahi vada")) {
                R.fail("product_by_id", "We gave the repository two other products, with the ids 12 and 7. GET /products/7 should find the one whose id is 7: compare p.id() with the id, not the place in the list.", "200 with the product whose id is 7", other);
            } else {
                R.pass("product_by_id", "{id} in the path became a long parameter, and a missing product is an honest 404.");
            }
        });
    }

    @Test
    void searchProducts() {
        R.task("search_products", () -> {
            MvcResult plain;
            try {
                plain = mvc.perform(get("/products/search")).andReturn();
            } catch (Exception e) {
                if (String.valueOf(NestedExceptionUtils.getMostSpecificCause(e).getMessage()).contains("declared as a primitive type")) {
                    R.fail("search_products", "GET /products/search without maxPrice stops with an error. A missing parameter is null, and an int cannot be null: use the object type for a whole number.", "200", "500");
                    return;
                }
                throw e;
            }
            if (plain.getResponse().getStatus() != 200) {
                R.fail("search_products", whyNoSearch(plain));
                return;
            }
            List<String> all = names("/products/search");
            List<String> cheap = names("/products/search?maxPrice=2000");
            List<String> byPrice = names("/products/search?sort=price");
            List<String> both = names("/products/search?maxPrice=3000&sort=price");
            List<String> free = names("/products/search?maxPrice=0");
            List<String> wantAll = List.of("Fruit custard", "Mango kulfi", "Paneer roll", "Samosa");
            if (!all.equals(wantAll)) {
                R.fail("search_products", "Without parameters, the search should return every product sorted by name.", wantAll.toString(), all.toString());
            } else if (!List.of("Mango kulfi", "Samosa").equals(cheap)) {
                R.fail("search_products", "maxPrice=2000 should keep only products costing 2000 paise or less, sorted by name.", "[Mango kulfi, Samosa]", String.valueOf(cheap));
            } else if (!List.of("Samosa", "Mango kulfi", "Fruit custard", "Paneer roll").equals(byPrice)) {
                R.fail("search_products", "sort=price should list the cheapest first.", "[Samosa, Mango kulfi, Fruit custard, Paneer roll]", String.valueOf(byPrice));
            } else if (!List.of("Samosa", "Mango kulfi", "Fruit custard").equals(both)) {
                R.fail("search_products", "Both parameters together, maxPrice=3000&sort=price, should filter and sort.", "[Samosa, Mango kulfi, Fruit custard]", String.valueOf(both));
            } else if (!List.of().equals(free)) {
                R.fail("search_products", "maxPrice=0 should find nothing: no product costs 0 paise or less. A missing maxPrice and maxPrice=0 are two different things; use an Integer that is null when the parameter is missing.", "[]", String.valueOf(free));
            } else if (!wantSix(false).equals(withSix("/products/search"))) {
                R.fail("search_products", "We put two more products into the repository: Papad for 900 paise, and a Thali for 12000. Without maxPrice there is no limit at all, so the dear Thali belongs in the answer too.", wantSix(false).toString(), String.valueOf(withSix("/products/search")));
            } else if (!wantSix(true).equals(withSix("/products/search?sort=price"))) {
                R.fail("search_products", "We put two more products into the repository: Papad for 900 paise, and a Thali for 12000. sort=price compares numbers, and 900 is less than 1800.", wantSix(true).toString(), String.valueOf(withSix("/products/search?sort=price")));
            } else {
                R.pass("search_products", "Optional query parameters with sensible defaults: one endpoint answers many questions.");
            }
        });
    }
}
