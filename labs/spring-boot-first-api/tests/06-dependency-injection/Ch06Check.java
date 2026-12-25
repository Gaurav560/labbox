package com.shop.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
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

    @Test
    void primaryGateway() {
        R.task("primary_gateway", () -> {
            String body = mvc.perform(get("/pay/5000")).andReturn().getResponse().getContentAsString();
            if (!body.equals("Paid Rs 50 by UPI")) {
                R.fail("primary_gateway", "GET /pay/5000 should pay with the UPI gateway.", "Paid Rs 50 by UPI", body);
                return;
            }
            try {
                ctx.getBean(gatewayType());
            } catch (NoUniqueBeanDefinitionException e) {
                R.fail("primary_gateway", "GET /pay/5000 pays by UPI, but only because CheckoutService asks for that bean by its name. Any other class that asks for a PaymentGateway would still stop the app. Mark the bean UpiGateway itself as the one to use when there is a choice.");
                return;
            }
            R.pass("primary_gateway", "Two beans fit, and @Primary told Spring which one to inject by default: the app starts and pays by UPI.");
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
            // The same controller, made by hand with other gateways: only code that uses the injected list can name them.
            Constructor<?> withList = null;
            for (Constructor<?> c : beanClass("GatewayController").getDeclaredConstructors()) {
                if (c.getParameterCount() == 1 && c.getParameterTypes()[0].isAssignableFrom(List.class)) {
                    withList = c;
                }
            }
            if (withList == null) {
                R.fail("all_gateways", "GET /gateways gives the right names today, but GatewayController does not ask Spring for the gateways: its constructor should take a List<PaymentGateway>. Then a new gateway appears in the answer by itself.");
                return;
            }
            withList.setAccessible(true);
            Object other = withList.newInstance(List.of(pretend("wallet"), pretend("cash"), pretend("netbanking")));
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
