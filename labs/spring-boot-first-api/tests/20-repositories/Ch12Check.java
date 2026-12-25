package com.shop.check;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Set;

import com.shop.product.Product;
import com.shop.product.ProductRepository;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.mockito.invocation.Invocation;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.data.jpa.repository.Query;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch12Check {
    static final Set<String> FROM_DATA_SQL = Set.of("KUL-1", "CUS-1", "SAM-1", "KAC-1", "BHE-1");

    @Autowired
    MockMvc mvc;
    @MockitoSpyBean
    ProductRepository repository;
    final JsonMapper json = new JsonMapper();

    @Test
    void findByCategory() {
        R.task("find_by_category", () -> {
            repository.save(new Product("Dahi vada", 3500, "snacks", "DAH-1"));
            try {
                Mockito.clearInvocations(repository);
                List<String> snacks = names("/products?category=snacks");
                Invocation query = calledWith("snacks", Collection.class);
                String called = Mockito.mockingDetails(repository).getInvocations().stream().map(i -> i.getMethod().getName() + "()").findFirst().orElse("nothing in the repository");
                List<String> sweets = names("/products?category=sweets");
                List<String> all = names("/products");
                List<String> wanted = List.of("Bhel puri", "Dahi vada", "Kachori", "Samosa");
                String declared = Arrays.stream(ProductRepository.class.getDeclaredMethods()).map(Method::getName).filter(n -> n.contains("Category")).findFirst().orElse(null);
                if (query == null && declared == null) {
                    R.fail("find_by_category", "ProductRepository has no derived query for the products of one category yet.");
                } else if (query == null) {
                    R.fail("find_by_category", "ProductRepository has a query for one category now, but GET /products?category=snacks does not use it. Call it in ProductController.list, with the category.", "a call of " + declared + "(\"snacks\")", "a call of " + called);
                } else if (query.getMethod().isAnnotationPresent(Query.class)) {
                    R.fail("find_by_category", "The method " + query.getMethod().getName() + " has an @Query. The task asks for a derived query: only a method name, from which Spring Data writes the query.");
                } else if (!wanted.equals(snacks)) {
                    R.fail("find_by_category", "GET /products?category=snacks should list the snacks sorted by name. (We added one snack, Dahi vada.)", wanted.toString(), String.valueOf(snacks));
                } else if (!wanted.equals(namesFrom(query))) {
                    R.fail("find_by_category", "The answer is right, but Java still does a part of the work: your query " + query.getMethod().getName() + " gives the products in another order. Let the query itself sort them.", wanted.toString(), String.valueOf(namesFrom(query)));
                } else if (!List.of("Fruit custard", "Mango kulfi").equals(sweets)) {
                    R.fail("find_by_category", "GET /products?category=sweets should list the sweets sorted by name.", "[Fruit custard, Mango kulfi]", String.valueOf(sweets));
                } else if (all == null || all.size() != 6) {
                    R.fail("find_by_category", "GET /products without a category should still list every product. Use the new query only when a category was given.", "6 products", all == null ? "an error" : all.size() + " products");
                } else if (!List.of().equals(names("/products?category=snack"))) {
                    R.fail("find_by_category", "GET /products?category=snack finds something, although no category has that name: your query takes every category that has the word somewhere in it. It should look for the category itself.", "[]", String.valueOf(names("/products?category=snack")));
                } else {
                    R.pass("find_by_category", "Spring Data read the method name and wrote the SQL: WHERE category = ? ORDER BY name.");
                }
            } finally {
                removeOurs();
            }
        });
    }

    @Test
    void skuConflict() {
        R.task("sku_conflict", () -> {
            try {
                Mockito.clearInvocations(repository);
                int duplicate = create("Kulfi again", "KUL-1");
                Invocation query = calledWith("KUL-1", boolean.class, Boolean.class);
                boolean saved = Mockito.mockingDetails(repository).getInvocations().stream().anyMatch(i -> i.getMethod().getName().startsWith("save"));
                int fresh = create("Rasmalai", "RAS-1");
                int again = create("Rasmalai", "RAS-1");
                boolean yesOrNo = query != null && (query.getMethod().getReturnType() == boolean.class || query.getMethod().getReturnType() == Boolean.class);
                if (query == null && duplicate != 409) {
                    R.fail("sku_conflict", "A product with a taken SKU still goes to the database, which refuses it, and the client gets a " + duplicate + ". Before saving, ask the repository whether the SKU exists, and answer 409 Conflict when it does.", "409", String.valueOf(duplicate));
                } else if (query == null || !yesOrNo) {
                    R.fail("sku_conflict", query == null
                            ? "The answer is 409, but the repository was not asked about the SKU before saving. Declare a derived query that answers yes or no, and call it first."
                            : "The query " + query.getMethod().getName() + " does not answer yes or no. Declare one that returns a boolean: its name begins with existsBy.");
                } else if (duplicate != 409) {
                    R.fail("sku_conflict", "Your query " + query.getMethod().getName() + " is asked, but a product with a taken SKU should be answered with 409 Conflict.", "409", String.valueOf(duplicate));
                } else if (saved) {
                    R.fail("sku_conflict", "The answer is 409, but save was called as well. Return the 409 before the line that saves.");
                } else if (fresh != 201) {
                    R.fail("sku_conflict", "A product with a new SKU should still be created.", "201", String.valueOf(fresh));
                } else if (again != 409) {
                    R.fail("sku_conflict", "We created a product with SKU RAS-1, and then a second one with the same SKU. The second should be answered with 409.", "409", String.valueOf(again));
                } else {
                    R.pass("sku_conflict", query.getMethod().getName() + " runs a cheap SELECT, and a clash is a clear 409 instead of a database error.");
                }
            } finally {
                removeOurs();
            }
        });
    }

    /**
     * The call of a repository method that was given this text (not save, which gets a Product), and whose answer has one of these types.
     * The learner may ask more than one question about it. When no call has such an answer: the first one, or null.
     */
    private Invocation calledWith(String text, Class<?>... answers) {
        List<Invocation> all = Mockito.mockingDetails(repository).getInvocations().stream().filter(i -> Arrays.asList(i.getArguments()).contains(text)).toList();
        return all.stream().filter(i -> Arrays.stream(answers).anyMatch(a -> a.isAssignableFrom(i.getMethod().getReturnType()))).findFirst().orElse(all.isEmpty() ? null : all.get(0));
    }

    /** What the learner's query gives by itself, without the controller. */
    private List<String> namesFrom(Invocation query) throws Exception {
        Object result = query.getMethod().invoke(repository, query.getArguments());
        List<String> names = new ArrayList<>();
        if (result instanceof Collection<?> products) {
            products.forEach(p -> names.add(((Product) p).getName()));
        }
        return names;
    }

    private List<String> names(String url) throws Exception {
        var response = mvc.perform(get(url)).andReturn().getResponse();
        if (response.getStatus() != 200) {
            return null;
        }
        List<Map<String, Object>> list = json.readValue(response.getContentAsString(), new TypeReference<>() {});
        return list.stream().map(m -> String.valueOf(m.get("name"))).toList();
    }

    /** Status of POST /products. An exception that the app does not handle is a 500 for the client. */
    private int create(String name, String sku) {
        try {
            return mvc.perform(post("/products").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"name\": \"" + name + "\", \"pricePaise\": 900, \"category\": \"sweets\", \"sku\": \"" + sku + "\"}")).andReturn().getResponse().getStatus();
        } catch (Exception e) {
            return 500;
        }
    }

    private void removeOurs() {
        repository.findAll().stream().filter(p -> !FROM_DATA_SQL.contains(p.getSku())).forEach(repository::delete);
    }
}
