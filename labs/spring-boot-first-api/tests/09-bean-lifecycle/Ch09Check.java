package com.shop.check;

import java.io.File;
import java.lang.annotation.Annotation;
import java.util.Arrays;
import java.util.regex.Pattern;

import com.shop.receipts.ReceiptPrinter;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.io.ClassPathResource;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/** The check brings a prices.csv of its own (project/src/main/resources): the three products of the lesson, and KAC-1. */
@ExtendWith(OutputCaptureExtension.class)
@SpringBootTest
@AutoConfigureMockMvc
class Ch09Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ConfigurableApplicationContext ctx;

    MockHttpServletResponse ask(String url) throws Exception {
        return mvc.perform(get(url)).andReturn().getResponse();
    }

    /** The name of the method of PriceCatalog that carries this mark, or null. */
    String marked(Class<? extends Annotation> mark) {
        return Arrays.stream(ctx.getBean("priceCatalog").getClass().getDeclaredMethods()).filter(m -> m.isAnnotationPresent(mark))
                .map(m -> m.getName()).findFirst().orElse(null);
    }

    @Test
    void postConstruct(CapturedOutput log) {
        R.task("post_construct", () -> {
            String task = "post_construct";
            long loaded = Pattern.compile("Loaded \\d+ prices").matcher(log.getAll()).results().count(); // before the first request
            String count = ask("/prices/count").getContentAsString();
            var kulfi = ask("/prices/KUL-1");
            String kachori = ask("/prices/KAC-1").getContentAsString();
            String called = marked(PostConstruct.class);
            if ("0".equals(count)) {
                R.fail(task, marked(PreDestroy.class) != null ? "The catalogue is empty. @PreDestroy marks a method that runs when the app shuts down, and that is too late. Spring should call load() right after it has created the bean."
                        : called != null ? "The catalogue is still empty: Spring calls " + called + "() after creating the bean, because the mark stands on that method. The file is read in load()."
                        : "The catalogue is empty: load() is never called. Mark it so Spring calls it once, right after creating the bean.", "the prices of prices.csv", "0 prices");
            } else if (!"4".equals(count)) {
                R.fail(task, "3".equals(count) && kachori.isEmpty() ? "Check has put one more product into prices.csv, KAC-1 for 2200, and your catalogue does not know it. The prices must come out of the file."
                        : "prices.csv has 4 products in this check, and the catalogue holds " + count + ". load() skips one line, the one with the headings, and puts every other line into the map.", "4 prices", count + " prices");
            } else if (kulfi.getStatus() != 200 || !"2000".equals(kulfi.getContentAsString())) {
                R.fail(task, "GET /prices/KUL-1 should answer 2000.", "2000", kulfi.getStatus() + " " + kulfi.getContentAsString());
            } else if (called == null) {
                R.fail(task, "The prices are there, but no method of PriceCatalog is marked with @PostConstruct (from jakarta.annotation). That mark says: call this once, right after the bean is created. Put it on load(), and take every other call of load() out.");
            } else if (loaded > 1) {
                R.fail(task, "load() ran " + loaded + " times while the app started: the log says so. The mark is enough. Take the other call out (does the constructor call load() too?).", "Loaded ... prices, once in the log", loaded + " times");
            } else if (!answersFromMemory()) {
                R.fail(task, "The prices are read from the file again for each request: we took prices.csv away after the start, and then GET /prices/KUL-1 failed. Read the file once, in the method with @PostConstruct, and answer from the map.");
            } else {
                R.pass(task, "The prices were loaded once, at start-up, after Spring created the bean: no request ever waits for the file.");
            }
        });
    }

    /** Takes prices.csv away for a moment: a catalogue that keeps the prices in memory does not notice. */
    boolean answersFromMemory() throws Exception {
        File built = new ClassPathResource("prices.csv").getFile();
        File source = new File("src/main/resources/prices.csv");
        File built2 = new File(built + ".away");
        File source2 = new File(source + ".away");
        built.renameTo(built2);
        source.renameTo(source2);
        try {
            return "2000".equals(ask("/prices/KUL-1").getContentAsString());
        } catch (Exception e) {
            return false;
        } finally {
            built2.renameTo(built);
            source2.renameTo(source);
        }
    }

    @Test
    void prototypeScope() {
        R.task("prototype_scope", () -> {
            String task = "prototype_scope";
            ask("/receipt/Mango kulfi");
            String second = ask("/receipt/Samosa").getContentAsString();
            String right = "[\"1 x Samosa\"]";
            String[] names = ctx.getBeanNamesForType(ReceiptPrinter.class, true, false);
            boolean proxy = ctx.getBeanFactory().containsBeanDefinition("scopedTarget.receiptPrinter");
            boolean prototype = names.length > 0 && !proxy && ctx.isPrototype(names[0]);
            if (second.equals(right) && prototype) {
                R.pass(task, "Each customer now gets a brand new receipt: prototype scope makes Spring create a fresh bean every time one is asked for.");
            } else if (second.equals(right)) {
                R.fail(task, proxy ? "The second receipt is right, but with this scope there is one receipt for each " + ctx.getBeanFactory().getBeanDefinition("scopedTarget.receiptPrinter").getScope() + ": everybody who asks during that time shares it. The task wants a new one each time somebody asks: the scope prototype."
                        : "The second receipt is right now, but the bean ReceiptPrinter is not in prototype scope: another class that asks Spring for a receipt would still get a shared one. Give the class ReceiptPrinter the scope prototype.");
            } else if (second.equals("[]")) {
                R.fail(task, "The receipt is empty now. " + (proxy ? "With a proxyMode, each call goes to a brand new receipt: add() writes into one, and lines() reads the next. @Scope needs only the name of the scope here." : "It should show what this customer bought."), right, second);
            } else if (prototype) {
                R.fail(task, "ReceiptPrinter has the scope prototype now, but the second receipt still shows the first customer's kulfi. So the lines are shared in another way: a static list, or one receipt that ReceiptController keeps for everybody. It should ask for a new one, with getObject(), for each customer.", right, second);
            } else {
                boolean controller = ctx.containsBean("receiptController") && ctx.isPrototype("receiptController");
                R.fail(task, controller ? "The scope stands on ReceiptController now, but the receipts are still shared. It belongs on the class that keeps the lines, ReceiptPrinter."
                        : "The second customer's receipt still shows the first customer's kulfi: every request gets the same shared ReceiptPrinter.", right, second);
            }
        });
    }
}
