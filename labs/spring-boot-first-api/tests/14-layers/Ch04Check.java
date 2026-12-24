package com.shop.check;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;

import com.shop.product.Product;
import com.shop.product.ProductController;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;

import com.shop.product.ProductRepository;
import com.shop.product.ProductService;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch04Check {
    @Autowired
    MockMvc mvc;
    @MockitoSpyBean
    ProductService service;
    @MockitoSpyBean
    ProductRepository repository;

    @Test
    void thinController() {
        R.task("thin_controller", () -> {
            Mockito.clearInvocations(service);
            String got = mvc.perform(get("/products/average-price")).andReturn().getResponse().getContentAsString();
            int direct = service.averagePrice();
            boolean delegated = Mockito.mockingDetails(service).getInvocations().stream()
                    .filter(i -> i.getMethod().getName().equals("averagePrice")).count() >= 2;
            if (direct != 3950) {
                R.fail("thin_controller", "ProductService.averagePrice() should work out the average of the four prices.", "3950", String.valueOf(direct));
            } else if (!delegated) {
                R.fail("thin_controller", "ProductService.averagePrice() is right, but GET /products/average-price does not call it: the controller still does the work itself.");
            } else if (!got.equals("3950")) {
                R.fail("thin_controller", "GET /products/average-price should answer the service's result.", "3950", got);
            } else if (knowsRepository()) {
                R.fail("thin_controller", "The service does the work now, but ProductController still holds a ProductRepository it no longer needs. Remove that field and the constructor parameter, so the controller can only go through the service.");
            } else if (!average(1000, 2000).equals("1500")) {
                R.fail("thin_controller", "We gave the repository two other products, for 1000 and 2000 paise. averagePrice() should work the average out from the repository's products.", "1500", average(1000, 2000));
            } else if (!average().equals("0")) {
                R.fail("thin_controller", "In a shop without any product, averagePrice() should give 0. Look for the empty list before you divide.", "0", average());
            } else {
                R.pass("thin_controller", "The controller only translates HTTP; the rule lives in the service, where any other caller can reuse it and a test can check it.");
            }
        });
    }

    /** What the service's average is when the repository holds products with these prices. */
    private String average(int... prices) {
        List<Product> products = new ArrayList<>();
        for (int p : prices) {
            products.add(new Product(products.size() + 1, "Product " + p, p));
        }
        Mockito.doReturn(List.copyOf(products)).when(repository).findAll();
        try {
            return String.valueOf(service.averagePrice());
        } catch (RuntimeException e) {
            return e.getClass().getSimpleName() + ": " + e.getMessage();
        } finally {
            Mockito.reset(repository);
        }
    }

    private static boolean knowsRepository() {
        return Stream.concat(
                Arrays.stream(ProductController.class.getDeclaredFields()).map(Field::getType),
                Arrays.stream(ProductController.class.getDeclaredConstructors()).flatMap(c -> Arrays.stream(c.getParameterTypes())))
                .anyMatch(t -> t == ProductRepository.class);
    }

    /** The names that the learner's findCheaperThan gives for one price. */
    private List<String> cheaperThan(int paise) throws Exception {
        Method find = Arrays.stream(ProductRepository.class.getDeclaredMethods())
                .filter(m -> m.getName().equals("findCheaperThan") && m.getParameterCount() == 1).findFirst().orElseThrow();
        find.setAccessible(true);
        Class<?> type = find.getParameterTypes()[0];
        Object value = type == long.class || type == Long.class ? (Object) (long) paise : paise;
        return ((List<?>) find.invoke(repository, value)).stream().map(p -> ((Product) p).name()).toList();
    }

    @Test
    void budgetProducts() {
        R.task("budget_products", () -> {
            Mockito.clearInvocations(repository);
            String got = mvc.perform(get("/products/budget")).andReturn().getResponse().getContentAsString();
            List<Object> asked = Mockito.mockingDetails(repository).getInvocations().stream()
                    .filter(i -> i.getMethod().getName().equals("findCheaperThan")).map(i -> i.getArguments()[0]).toList();
            boolean viaRepo = !asked.isEmpty();
            boolean right = got.contains("Mango kulfi") && got.contains("Fruit custard") && got.contains("Samosa") && !got.contains("Paneer roll");
            if (!right) {
                R.fail("budget_products", "GET /products/budget should list the three products under Rs 50 (5000 paise).", "Mango kulfi, Fruit custard, Samosa", got);
            } else if (!viaRepo) {
                R.fail("budget_products", "The list is right, but the service does not ask the repository's findCheaperThan for it.");
            } else if (!asked.stream().allMatch(a -> String.valueOf(a).equals("5000"))) {
                R.fail("budget_products", "budgetProducts() should ask the repository for the products cheaper than BUDGET_PAISE.", "findCheaperThan(5000)", "findCheaperThan(" + asked.get(0) + ")");
            } else if (!cheaperThan(3000).equals(List.of("Mango kulfi", "Samosa"))) {
                R.fail("budget_products", "findCheaperThan(3000) should give the products whose price is below 3000 paise. The fruit custard costs exactly 3000, so it is not one of them.", "[Mango kulfi, Samosa]", cheaperThan(3000).toString());
            } else {
                R.pass("budget_products", "Each layer does one job: the controller asks the service, the service applies the Rs 50 rule, and the repository fetches the data.");
            }
        });
    }
}
