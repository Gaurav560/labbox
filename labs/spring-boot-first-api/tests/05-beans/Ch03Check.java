package com.shop.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.util.Arrays;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch03Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    /** Does Spring put this type straight into a field (@Autowired on it), instead of handing it to the constructor? */
    static boolean injectedIntoField(Object controller, String type) {
        for (Field f : controller.getClass().getDeclaredFields()) {
            if (f.getType().getSimpleName().equals(type) && Arrays.stream(f.getAnnotations())
                    .anyMatch(a -> a.annotationType().getSimpleName().matches("Autowired|Inject|Resource"))) {
                return true;
            }
        }
        return false;
    }

    @Test
    void priceService() {
        R.task("price_service", () -> {
            Class<?> calc = Class.forName(ctx.getBean("priceController").getClass().getPackageName() + ".PriceCalculator");
            if (ctx.getBeanNamesForType(calc).length == 0) {
                R.fail("price_service", "PriceCalculator is not a bean yet: Spring has not created one. Put @Service on the class.");
                return;
            }
            boolean injected = Arrays.stream(ctx.getBean("priceController").getClass().getDeclaredConstructors())
                    .map(Constructor::getParameterTypes).anyMatch(ps -> Arrays.asList(ps).contains(calc));
            String got = mvc.perform(get("/kulfi/price")).andReturn().getResponse().getContentAsString();
            if (!injected && injectedIntoField(ctx.getBean("priceController"), "PriceCalculator")) {
                R.fail("price_service", "The price is right, but Spring puts the PriceCalculator straight into the field, because of the annotation on it. This task asks for a constructor with a PriceCalculator: then the field can be final, and everybody sees what the class needs.");
            } else if (!injected && got.equals("2360")) {
                R.fail("price_service", "The price is right, but PriceController does not ask for a PriceCalculator in its constructor yet. A calculator made with new is not the one that Spring made.");
            } else if (!injected) {
                R.fail("price_service", "PriceController does not ask for a PriceCalculator in its constructor yet.", "2360", got);
            } else if (got.equals("2360")) {
                R.pass("price_service", "Spring created one PriceCalculator and passed it to PriceController's constructor: dependency injection, with no new in sight.");
            } else if (got.equals("0")) {
                R.fail("price_service", "Spring passes a PriceCalculator to the constructor, but the field is still empty (null). Store the parameter in the field: this.calculator stands on the left of the equals sign.", "2360", got);
            } else {
                R.fail("price_service", "GET /kulfi/price should be 2000 paise plus 18% GST.", "2360", got);
            }
        });
    }

    @Test
    void oneCounter() {
        R.task("one_counter", () -> {
            int before = Integer.parseInt(mvc.perform(get("/stats")).andReturn().getResponse().getContentAsString());
            mvc.perform(get("/"));
            mvc.perform(get("/"));
            int after = Integer.parseInt(mvc.perform(get("/stats")).andReturn().getResponse().getContentAsString());
            if (after - before == 2 && injectedIntoField(ctx.getBean("homeController"), "VisitCounter")) {
                R.fail("one_counter", "The counting is right now, but Spring puts the VisitCounter straight into the field of HomeController, because of the annotation on it. This task asks for it in the constructor, the way StatsController does it.");
            } else if (after - before == 2) {
                R.pass("one_counter", "Both controllers share the one VisitCounter Spring made: a bean is a single object, shared by everyone who asks for it.");
            } else {
                R.fail("one_counter", "Two visits to / did not show up in /stats: HomeController still counts on a VisitCounter of its own (made with new). Ask for it in the constructor instead.", "2 more visits", (after - before) + " more");
            }
        });
    }
}
