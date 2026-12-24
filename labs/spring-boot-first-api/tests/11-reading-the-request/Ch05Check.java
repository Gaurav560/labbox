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
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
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
        List<Map<String, Object>> list = json.readValue(r.getResponse().getContentAsString(), new TypeReference<>() {});
        return list.stream().map(m -> String.valueOf(m.get("name"))).toList();
    }

    @Test
    void productById() {
        R.task("product_by_id", () -> {
            var one = mvc.perform(get("/products/3")).andReturn().getResponse();
            boolean readsTheList = Mockito.mockingDetails(repository).getInvocations().stream().anyMatch(i -> i.getMethod().getName().equals("findAll"));
            int missing = mvc.perform(get("/products/99")).andReturn().getResponse().getStatus();
            int words = mvc.perform(get("/products/abc")).andReturn().getResponse().getStatus();
            String samosa = "{\"id\":3,\"name\":\"Samosa\",\"pricePaise\":1800}";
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
            List<String> all = names("/products/search");
            if (all == null) {
                R.fail("search_products", "GET /products/search is not mapped yet.");
                return;
            }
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
            } else {
                R.pass("search_products", "Optional query parameters with sensible defaults: one endpoint answers many questions.");
            }
        });
    }
}
