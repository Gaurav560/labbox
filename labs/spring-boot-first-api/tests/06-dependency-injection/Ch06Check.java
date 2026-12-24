package com.shop.check;

import java.lang.reflect.Constructor;
import java.lang.reflect.Proxy;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch06Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    /** The interface PaymentGateway, wherever the learner keeps it. */
    Class<?> gatewayType() throws Exception {
        return Class.forName(ctx.getBean("upiGateway").getClass().getPackageName() + ".PaymentGateway");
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
            if (!body.equals(want)) {
                R.fail("all_gateways", "GET /gateways should list the names of all gateways, A to Z.", want, body);
                return;
            }
            // The same controller, made by hand with other gateways: only code that uses the injected list can name them.
            Constructor<?> withList = null;
            for (Constructor<?> c : ctx.getBean("gatewayController").getClass().getDeclaredConstructors()) {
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
            if (three.equals("[\"cash\",\"netbanking\",\"wallet\"]")) {
                R.pass("all_gateways", "Spring put every PaymentGateway bean into your List: add a wallet gateway tomorrow, and it appears here with no other change.");
            } else {
                R.fail("all_gateways", "We gave your controller three other gateways: wallet, cash and netbanking. GET /gateways should then name those three, A to Z. Build the answer from the list in the constructor.", "[\"cash\",\"netbanking\",\"wallet\"]", three);
            }
        });
    }
}
