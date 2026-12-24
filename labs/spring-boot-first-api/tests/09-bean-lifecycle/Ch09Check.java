package com.shop.check;

import java.util.Arrays;

import jakarta.annotation.PostConstruct;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch09Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    @Test
    void postConstruct() {
        R.task("post_construct", () -> {
            String count = mvc.perform(get("/prices/count")).andReturn().getResponse().getContentAsString();
            var kulfi = mvc.perform(get("/prices/KUL-1")).andReturn().getResponse();
            if (!"3".equals(count)) {
                R.fail("post_construct", "The catalogue is empty: load() is never called. Mark it so Spring calls it once, right after creating the bean.", "3 prices", count + " prices");
            } else if (kulfi.getStatus() != 200 || !"2000".equals(kulfi.getContentAsString())) {
                R.fail("post_construct", "GET /prices/KUL-1 should answer 2000.", "2000", kulfi.getStatus() + " " + kulfi.getContentAsString());
            } else if (Arrays.stream(ctx.getBean("priceCatalog").getClass().getDeclaredMethods()).noneMatch(m -> m.isAnnotationPresent(PostConstruct.class))) {
                R.fail("post_construct", "The prices are there, but your own code calls load(). Let Spring call it: mark the method load() with @PostConstruct (from jakarta.annotation), and take the other call out.");
            } else {
                R.pass("post_construct", "The prices were loaded once, at start-up, after Spring created the bean: no request ever waits for the file.");
            }
        });
    }

    @Test
    void prototypeScope() {
        R.task("prototype_scope", () -> {
            mvc.perform(get("/receipt/Mango kulfi")).andReturn();
            String second = mvc.perform(get("/receipt/Samosa")).andReturn().getResponse().getContentAsString();
            if (second.equals("[\"1 x Samosa\"]") && !ctx.isPrototype(ctx.getBeanNamesForType(ctx.getType("receiptPrinter"))[0])) {
                R.fail("prototype_scope", "The second receipt is right now, but the bean ReceiptPrinter is not in prototype scope: another class that asks Spring for a receipt would still get a shared one. Give the class ReceiptPrinter the scope prototype.");
            } else if (second.equals("[\"1 x Samosa\"]")) {
                R.pass("prototype_scope", "Each customer now gets a brand new receipt: prototype scope makes Spring create a fresh bean every time one is asked for.");
            } else {
                R.fail("prototype_scope", "The second customer's receipt still shows the first customer's kulfi: every request gets the same shared ReceiptPrinter.", "[\"1 x Samosa\"]", second);
            }
        });
    }
}
