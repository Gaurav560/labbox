package com.shop.check;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import com.shop.product.Product;
import com.shop.product.ProductController;
import com.shop.product.ProductRepository;
import jakarta.persistence.EntityManagerFactory;
import jakarta.servlet.ServletException;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.data.jpa.repository.Query;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch14Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ProductRepository repository;
    @Autowired
    EntityManagerFactory emf;
    final JsonMapper json = new JsonMapper();

    @Test
    void pagedProducts() {
        R.task("paged_products", () -> {
            Class<?> other = Arrays.stream(ProductController.class.getDeclaredMethods()).flatMap(m -> Arrays.stream(m.getParameterTypes()))
                    .filter(t -> t.getSimpleName().equals("Pageable") && !t.getName().startsWith("org.springframework.")).findFirst().orElse(null);
            if (other != null) {
                R.fail("paged_products", "ProductController imports " + other.getName() + ", another class that is called Pageable too. Spring fills only its own: import org.springframework.data.domain.Pageable.", "org.springframework.data.domain.Pageable", other.getName());
                return;
            }
            String body = mvc.perform(get("/products?page=1&size=2&sort=name")).andReturn().getResponse().getContentAsString();
            if (!body.startsWith("{") || !(json.readValue(body, Map.class).get("content") instanceof List)) {
                R.fail("paged_products", "GET /products should return a page (with content and page fields), not a plain list.", "{\"content\": [...], \"page\": {...}}", body.length() > 120 ? body.substring(0, 120) + "..." : body);
                return;
            }
            String second = page("/products?page=1&size=2&sort=name");
            String dearest = page("/products?page=0&size=3&sort=pricePaise,desc");
            String all = page("/products?sort=name");
            if (!second.equals("[Kachori, Mango kulfi] of 6")) {
                R.fail("paged_products", "Page 1 (the second page) of 2, sorted by name, should hold Kachori and Mango kulfi, out of 6 products.", "[Kachori, Mango kulfi] of 6", second);
            } else if (!dearest.equals("[Bhel puri, Fruit custard, Vada pav] of 6")) {
                R.fail("paged_products", "The client chooses page, size and order. For ?page=0&size=3&sort=pricePaise,desc the page should hold the three most expensive products.", "[Bhel puri, Fruit custard, Vada pav] of 6", dearest);
            } else if (!firstPage(all)) {
                R.fail("paged_products", "When the client sends no page and no size, the first page should come, in a size that you or Spring choose (Spring takes 20), and the total of all six products.", "[Bhel puri, Fruit custard, Kachori, Mango kulfi, Samosa, Vada pav] of 6", all);
            } else if (readFor("/products?page=2&size=2&sort=name") >= 6) {   // the last page: only whoever reads the whole table reads six
                long read = readFor("/products?page=2&size=2&sort=name");
                R.fail("paged_products", "The page is right, but for its 2 products your code read " + read + " products from the database, and then Java cut the page out. With a hundred thousand products that would be slow. Give the Pageable to findAll: then only the products of the page leave the database.", "2 products read", read + " products read");
            } else {
                R.pass("paged_products", "Pageable turned ?page=1&size=2&sort=name into LIMIT, OFFSET and ORDER BY, and the page reports the total for the client." + askedTwice("/products?page=1&size=2&sort=name"));
            }
        });
    }

    @Test
    void priceRange() {
        R.task("price_range", () -> {
            Method query = Arrays.stream(ProductRepository.class.getDeclaredMethods()).filter(m -> m.getName().equals("inPriceRange")).findFirst().orElse(null);
            Query written = query == null ? null : query.getAnnotation(Query.class);
            if (written == null) {
                R.fail("price_range", query == null ? "ProductRepository has no method inPriceRange yet." : "ProductRepository has inPriceRange, but no @Query on it. Write the query in JPQL above the method.");
            } else if (written.nativeQuery()) {
                R.fail("price_range", "The query is plain SQL (nativeQuery = true). The task asks for JPQL, which talks about the entity Product and its field pricePaise.");
            } else if (written.value().contains("?")) {
                R.fail("price_range", "The query uses numbered parameters. The task asks for named ones: a colon and a name, like :city in the example.");
            } else {
                String problem = wrong(query, 2000, 3000, "[Mango kulfi, Kachori, Vada pav, Fruit custard]");
                if (problem == null) {
                    problem = wrong(query, 1800, 2000, "[Samosa, Mango kulfi]");
                }
                if (problem == null && readFor("/products/price-range?min=1800&max=2000") >= 6) {
                    R.fail("price_range", "The answer is right, but the controller does not take it from your query: for these 2 products it read " + readFor("/products/price-range?min=1800&max=2000") + " from the database. Let priceRange return what inPriceRange gives back.", "2 products read", readFor("/products/price-range?min=1800&max=2000") + " products read");
                } else if (problem == null) {
                    R.pass("price_range", "A JPQL query with named parameters: both ends are included, and ORDER BY ran in the database." + askedTwice("/products/price-range?min=1800&max=2000"));
                }
            }
        });
    }

    /** Asks the repository, then the web address. Reports the first wrong answer; null when both are right. */
    private String wrong(Method query, int min, int max, String expected) throws Exception {
        String task = "the products from " + min + " to " + max + " paise, both included, cheapest first";
        String direct;
        try {
            Object result = query.invoke(repository, min, max);
            direct = result instanceof List<?> l ? l.stream().map(p -> ((Product) p).getName()).toList().toString() : String.valueOf(result);
        } catch (InvocationTargetException e) {
            direct = String.valueOf(e.getCause().getMessage()).lines().findFirst().orElse("an error");
        }
        if (!expected.equals(direct)) {
            R.fail("price_range", "inPriceRange(" + min + ", " + max + ") should give " + task + ".", expected, direct);
            return direct;
        }
        String url = "/products/price-range?min=" + min + "&max=" + max;
        String body = mvc.perform(get(url)).andReturn().getResponse().getContentAsString();
        List<Map<String, Object>> list = json.readValue(body, new TypeReference<>() {});
        String names = list.stream().map(m -> m.get("name")).toList().toString();
        if (!expected.equals(names)) {
            R.fail("price_range", "The query is right. Now let the controller return its result: GET " + url + " should list " + task + ".", expected, names);
            return names;
        }
        return null;
    }

    /** Is this the first page of the six products by name, whatever its size? */
    private static boolean firstPage(String page) {
        List<String> six = List.of("Bhel puri", "Fruit custard", "Kachori", "Mango kulfi", "Samosa", "Vada pav");
        return IntStream.rangeClosed(1, 6).anyMatch(n -> page.equals(six.subList(0, n) + " of 6"));
    }

    /** How many products left the database to answer this request. */
    private long readFor(String url) throws Exception {
        Statistics stats = emf.unwrap(SessionFactory.class).getStatistics();
        stats.setStatisticsEnabled(true);
        stats.clear();
        mvc.perform(get(url));
        long read = stats.getEntityLoadCount();
        stats.setStatisticsEnabled(false);
        return read;
    }

    /** For the pass message: these two products left the database more than once, for one request. */
    private String askedTwice(String url) throws Exception {
        return readFor(url) <= 2 ? "" : " One thing to tidy up: for one request your code asks the database for the same products more than once. Keep the first answer in a variable.";
    }

    /** One page as a short text, such as "[Kachori, Mango kulfi] of 6". */
    private String page(String url) throws Exception {
        MockHttpServletResponse response;
        try {
            response = mvc.perform(get(url)).andReturn().getResponse();
        } catch (ServletException e) { // nobody handled it: a client would get a 500
            return "status 500";
        }
        if (response.getStatus() != 200) {
            return "status " + response.getStatus();
        }
        Map<?, ?> page = json.readValue(response.getContentAsString(), Map.class);
        List<?> names = ((List<?>) page.get("content")).stream().map(x -> ((Map<?, ?>) x).get("name")).toList();
        Object total = page.get("page") instanceof Map<?, ?> m ? m.get("totalElements") : page.get("totalElements");
        return names + " of " + total;
    }
}
