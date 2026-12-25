package com.shop.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.support.StaticListableBeanFactory;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.util.ClassUtils;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch06Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    /** The bean's class with this simple name. The bean itself may have any name: @Component("upi") is in the lesson. */
    Class<?> beanClass(String simpleName) {
        return Stream.of(ctx.getBeanDefinitionNames()).map(ctx::getType).filter(t -> t != null).map(t -> (Class<?>) ClassUtils.getUserClass(t))
                .filter(t -> t.getSimpleName().equals(simpleName)).findFirst()
                .orElseThrow(() -> new IllegalStateException("Spring has made no bean of the class " + simpleName));
    }

    /** The interface PaymentGateway, wherever the learner keeps it. */
    Class<?> gatewayType() throws Exception {
        return Class.forName(beanClass("GatewayController").getPackageName() + ".PaymentGateway");
    }

    /** The names of the gateway beans whose class has this simple name. */
    List<String> beansOf(String simpleName) throws Exception {
        return Stream.of(ctx.getBeanNamesForType(gatewayType())).filter(n -> ClassUtils.getUserClass(ctx.getType(n)).getSimpleName().equals(simpleName)).toList();
    }

    @Test
    void primaryGateway() {
        R.task("primary_gateway", () -> {
            String task = "primary_gateway";
            String body = mvc.perform(get("/pay/5000")).andReturn().getResponse().getContentAsString();
            List<String> upi = beansOf("UpiGateway");
            if (upi.isEmpty()) {
                R.fail(task, "UpiGateway is not a bean any more, so nobody can pay with it. Leave its @Component there: the new mark stands beside it.", "Paid Rs 50 by UPI", body);
                return;
            }
            if (beansOf("CardGateway").isEmpty()) {
                R.fail(task, "The app pays by UPI now, but only because CardGateway is not a bean any more: the shop has lost its second way to pay. Give CardGateway its @Component back, and mark UpiGateway as the one to use when there is a choice.");
                return;
            }
            if (!body.equals("Paid Rs 50 by UPI")) {
                R.fail(task, "GET /pay/5000 should pay with the UPI gateway.", "Paid Rs 50 by UPI", body);
                return;
            }
            if (upi.size() > 1) {
                R.fail(task, "The app pays by UPI, but Spring makes " + upi.size() + " UpiGateways now: " + String.join(" and ", upi) + ". The class is a bean already. It needs only the mark, on the class itself.");
                return;
            }
            Object main;
            try {
                main = ctx.getBean(gatewayType());
            } catch (NoUniqueBeanDefinitionException e) {
                R.fail(task, "GET /pay/5000 pays by UPI, but only because CheckoutService asks for that bean by its name. Any other class that asks for a PaymentGateway would still stop the app. Mark the bean UpiGateway itself as the one to use when there is a choice.");
                return;
            }
            if (!ClassUtils.getUserClass(main).getSimpleName().equals("UpiGateway")) {
                R.fail(task, "The receipt says UPI, but the gateway that Spring chooses is " + ClassUtils.getUserClass(main).getSimpleName() + ". The mark belongs on UpiGateway, and the other classes stay as they were.");
            } else if (!((ConfigurableApplicationContext) ctx).getBeanFactory().getMergedBeanDefinition(upi.get(0)).isPrimary()) {
                boolean stepsBack = beansOf("CardGateway").stream().allMatch(n -> ((ConfigurableApplicationContext) ctx).getBeanFactory().getMergedBeanDefinition(n).isFallback());
                R.fail(task, stepsBack ? "The app pays by UPI, because the other gateway steps back. With a third gateway Spring could not choose again. Mark UpiGateway itself as the main one: then it does not matter how many others there are."
                        : "The app pays by UPI, but UpiGateway does not carry the mark that the task asks for: the one whose import line stands in the text. It says to everybody who reads the class that this is the main gateway.");
            } else {
                R.pass(task, "Two beans fit, and @Primary told Spring which one to inject by default: the app starts and pays by UPI.");
            }
        });
    }

    Object pretend(String name) throws Exception {
        Class<?> type = gatewayType();
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[] {type}, (p, m, a) -> switch (m.getName()) {
            case "name", "toString" -> name;
            case "pay" -> "";
            case "hashCode" -> name.hashCode();
            case "equals" -> p == a[0];
            default -> null;
        });
    }

    @Test
    void allGateways() {
        R.task("all_gateways", () -> {
            String want = "[\"card\",\"upi\"]";
            String body = mvc.perform(get("/gateways")).andReturn().getResponse().getContentAsString();
            if (body.equals("[]")) {
                R.fail("all_gateways", "GET /gateways still returns an empty list. Take a List<PaymentGateway> in a constructor and return the names.", want, body);
                return;
            }
            if (body.startsWith("[{")) {
                R.fail("all_gateways", "GET /gateways answers with the gateways themselves. It should give their names: ask each gateway for its name().", want, body);
                return;
            }
            if (!body.equals(want)) {
                R.fail("all_gateways", "GET /gateways should list the names of all gateways, A to Z.", want, body);
                return;
            }
            // The same controller, made by hand with other gateways: only code that uses the injected ones can name them.
            Map<String, Object> others = new LinkedHashMap<>();
            for (String name : List.of("wallet", "cash", "netbanking")) {
                others.put(name + "Gateway", pretend(name));
            }
            Constructor<?> withAll = null;
            Object given = null;
            for (Constructor<?> c : beanClass("GatewayController").getDeclaredConstructors()) {
                if (c.getParameterCount() == 1) {
                    Class<?> asked = c.getParameterTypes()[0];
                    Object all = asked.isAssignableFrom(List.class) ? List.copyOf(others.values()) : asked == Set.class ? new LinkedHashSet<>(others.values())
                            : asked == Map.class ? others : asked == ObjectProvider.class ? new StaticListableBeanFactory(others).getBeanProvider(gatewayType()) : null;
                    if (all != null) {
                        withAll = c;
                        given = all;
                    }
                }
            }
            boolean byField = Arrays.stream(beanClass("GatewayController").getDeclaredFields())
                    .anyMatch(f -> Arrays.stream(f.getAnnotations()).anyMatch(a -> a.annotationType().getSimpleName().matches("Autowired|Inject|Resource")));
            if (withAll == null) {
                R.fail("all_gateways", byField ? "GET /gateways gives the right names, but Spring puts the gateways straight into the field, because of the annotation on it. This task asks for a constructor that takes the List<PaymentGateway>: then the field can be final."
                        : "GET /gateways gives the right names today, but GatewayController does not ask Spring for all the gateways: its constructor should take a List<PaymentGateway>. Then a new gateway appears in the answer by itself.");
                return;
            }
            withAll.setAccessible(true);
            Object other = withAll.newInstance(given);
            String three = MockMvcBuilders.standaloneSetup(other).build().perform(get("/gateways")).andReturn().getResponse().getContentAsString();
            String sorted = "[\"cash\",\"netbanking\",\"wallet\"]";
            boolean allThree = three.startsWith("[\"") && List.of(new JsonMapper().readValue(three, String[].class)).containsAll(List.of("cash", "netbanking", "wallet"));
            if (allThree && !three.equals(sorted)) {
                R.fail("all_gateways", "We gave your controller three other gateways, and it names all three, but not from A to Z. With card and upi the order was right by chance. Sort the names before you return them.", sorted, three);
            } else if (three.equals(sorted)) {
                R.pass("all_gateways", "Spring put every PaymentGateway bean into your List: add a wallet gateway tomorrow, and it appears here with no other change.");
            } else {
                R.fail("all_gateways", "We gave your controller three other gateways: wallet, cash and netbanking. GET /gateways should then name those three, A to Z. Build the answer from the list in the constructor.", sorted, three);
            }
        });
    }
}
