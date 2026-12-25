package com.shop.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.util.Arrays;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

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

    /** For the pass message: the constructor fills the field, and an annotation on the field lets Spring fill it once more. */
    static String filledTwice(Object controller, String type) {
        return injectedIntoField(controller, type) ? " One thing to tidy up: the field still has an annotation of its own, so Spring fills it a second time. The constructor is enough: take the annotation away, and the field can be final." : "";
    }

    /** Does this class take a bean of this type, or a way to get it, in a constructor? */
    static boolean asksInConstructor(Object controller, Class<?> type) {
        return Arrays.stream(controller.getClass().getDeclaredConstructors()).flatMap(c -> Arrays.stream(c.getGenericParameterTypes()))
                .anyMatch(p -> p.getTypeName().contains(type.getName()));
    }

    /** The object of this type that the controller keeps in a field, or null. */
    static Object kept(Object controller, Class<?> type) throws IllegalAccessException {
        for (Field f : controller.getClass().getDeclaredFields()) {
            if (f.getType() == type) {
                f.setAccessible(true);
                return f.get(controller);
            }
        }
        return null;
    }

    /** A method that somebody took for a constructor: void PriceController(...). */
    static boolean methodInPlaceOfConstructor(Object controller) {
        return Arrays.stream(controller.getClass().getDeclaredMethods()).anyMatch(m -> m.getName().equals(controller.getClass().getSimpleName()));
    }

    /** GET /kulfi/price of a controller that got our own calculator, which says 7 for every price; or "7" when the constructor wants more. */
    static String withOurCalculator(Object controller, Class<?> calc) throws Exception {
        Constructor<?> one = Arrays.stream(controller.getClass().getDeclaredConstructors())
                .filter(c -> c.getParameterCount() == 1 && c.getParameterTypes()[0] == calc).findFirst().orElse(null);
        if (one == null) {
            return "7";
        }
        one.setAccessible(true);
        Object ours = Mockito.mock(calc, i -> i.getMethod().getReturnType() == int.class ? (Object) 7 : null);
        return MockMvcBuilders.standaloneSetup(one.newInstance(ours)).build().perform(get("/kulfi/price")).andReturn().getResponse().getContentAsString();
    }

    @Test
    void priceService() {
        R.task("price_service", () -> {
            String task = "price_service";
            Object controller = ctx.getBean("priceController");
            Class<?> calc = Class.forName(controller.getClass().getPackageName() + ".PriceCalculator");
            if (ctx.getBeanNamesForType(calc).length == 0) {
                R.fail(task, "PriceCalculator is not a bean yet: Spring has not created one. Put @Service on the class.");
                return;
            }
            Object bean = ctx.getBean(calc);
            Object kept = kept(controller, calc);
            boolean asks = asksInConstructor(controller, calc);
            String got = mvc.perform(get("/kulfi/price")).andReturn().getResponse().getContentAsString();
            if (!asks && methodInPlaceOfConstructor(controller)) {
                R.fail(task, "PriceController(...) is a method in your class, not a constructor, because a type stands in front of its name. A constructor has none: take the word (void?) away.");
            } else if (!asks && injectedIntoField(controller, "PriceCalculator")) {
                R.fail(task, "The price is right, but Spring puts the PriceCalculator straight into the field, because of the annotation on it. This task asks for a constructor with a PriceCalculator: then the field can be final, and everybody sees what the class needs.");
            } else if (!asks && kept == bean) {
                R.fail(task, "The price is right, and the calculator is the one that Spring made, but it comes in through a method. This task asks for a constructor with a PriceCalculator: then the field can be final, and nobody can forget the call.");
            } else if (!asks && got.equals("2360")) {
                R.fail(task, "The price is right, but PriceController does not ask for a PriceCalculator in its constructor yet. A calculator made with new is not the one that Spring made.");
            } else if (!asks) {
                R.fail(task, "PriceController does not ask for a PriceCalculator in its constructor yet.", "2360", got);
            } else if (got.equals("0") && controller.getClass().getDeclaredConstructors().length > 1) {
                R.fail(task, "PriceController has more than one constructor, and Spring took the one without parameters. So nobody filled the field. Keep only the constructor that takes the PriceCalculator.", "2360", got);
            } else if (got.equals("0")) {
                R.fail(task, "Spring passes a PriceCalculator to the constructor, but the field is still empty (null). Store the parameter in the field: this.calculator stands on the left of the equals sign.", "2360", got);
            } else if (!got.equals("2360")) {
                R.fail(task, "GET /kulfi/price should be 2000 paise plus 18% GST.", "2360", got);
            } else if (kept != null && kept != bean) {
                R.fail(task, "The constructor gets a PriceCalculator from Spring, but the field holds another one, made with new. Keep the one that comes in.");
            } else if (!withOurCalculator(controller, calc).equals("7")) {
                R.fail(task, "The price is right, but it does not come from the calculator: we gave PriceController one that answers 7 for everything, and GET /kulfi/price did not say 7. Let kulfiPrice() ask the calculator in the field.", "7", withOurCalculator(controller, calc));
            } else {
                R.pass(task, "Spring created one PriceCalculator and passed it to PriceController's constructor: dependency injection, with no new in sight." + filledTwice(controller, "PriceCalculator"));
            }
        });
    }

    @Test
    void oneCounter() {
        R.task("one_counter", () -> {
            String task = "one_counter";
            Object home = ctx.getBean("homeController");
            Class<?> type = Class.forName(home.getClass().getPackageName() + ".VisitCounter");
            String name = ctx.getBeanNamesForType(type)[0];
            Object bean = ctx.getBean(name);
            Object kept = kept(home, type);
            boolean asks = asksInConstructor(home, type);
            int before = Integer.parseInt(mvc.perform(get("/stats")).andReturn().getResponse().getContentAsString());
            mvc.perform(get("/"));
            mvc.perform(get("/"));
            int more = Integer.parseInt(mvc.perform(get("/stats")).andReturn().getResponse().getContentAsString()) - before;
            if (more == 2 && !asks && injectedIntoField(home, "VisitCounter")) {
                R.fail(task, "The counting is right now, but Spring puts the VisitCounter straight into the field of HomeController, because of the annotation on it. This task asks for it in the constructor, the way StatsController does it.");
            } else if (more == 2 && !asks) {
                R.fail(task, "The numbers are right, but HomeController does not ask for the VisitCounter in its constructor. This task is about that: Spring made one counter, and every class that needs it asks for it, the way StatsController does.");
            } else if (more == 2) {
                R.pass(task, "Both controllers share the one VisitCounter Spring made: a bean is a single object, shared by everyone who asks for it." + filledTwice(home, "VisitCounter"));
            } else if (!ctx.isSingleton(name)) {
                R.fail(task, "Two visits to / did not show up in /stats: VisitCounter has another scope now, so Spring makes one for each class that asks. Leave VisitCounter as it was: one object for everybody.", "2 more visits", more + " more");
            } else if (asks && kept != null && kept != bean) {
                R.fail(task, "Two visits to / did not show up in /stats: the constructor of HomeController gets Spring's VisitCounter, but the field holds another one, made with new. Keep the one that comes in.", "2 more visits", more + " more");
            } else if (asks && kept == bean) {
                R.fail(task, "HomeController has Spring's counter now, but two visits to / changed /stats by " + more + ". For each visit, home() should call counter.add() once.", "2 more visits", more + " more");
            } else {
                R.fail(task, "Two visits to / did not show up in /stats: HomeController still counts on a VisitCounter of its own (made with new). Ask for it in the constructor instead.", "2 more visits", more + " more");
            }
        });
    }
}
