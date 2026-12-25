package com.shop.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.core.env.Environment;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch02Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    Environment env;

    static final Path JAVA = Path.of("src/main/java");
    static final String GREETING = "Welcome to the Shop API";

    /** {package, folder} of every StatusController.java in the project. */
    static List<String[]> statusControllers() throws Exception {
        List<String[]> found = new ArrayList<>();
        try (var files = Files.walk(JAVA)) {
            for (Path p : files.filter(f -> f.getFileName().toString().equals("StatusController.java")).toList()) {
                var m = Pattern.compile("(?m)^\\s*package\\s+([\\w.]+)\\s*;").matcher(Files.readString(p));
                Path parent = JAVA.relativize(p).getParent();
                if (m.find()) {
                    found.add(new String[] {m.group(1), parent == null ? "" : parent.toString()});
                }
            }
        }
        return found;
    }

    /** Is this package the one of the learner's @SpringBootApplication class, or below it? (This check lies right below it.) */
    static boolean scanned(String pkg) {
        String top = Ch02Check.class.getPackageName().replaceFirst("\\.check$", "");
        return pkg.equals(top) || pkg.startsWith(top + ".");
    }

    static boolean inTheJavaCode(String text) throws Exception {
        try (var files = Files.walk(JAVA)) {
            for (Path p : files.filter(f -> f.toString().endsWith(".java")).toList()) {
                if (Files.readString(p).contains(text)) {
                    return true;
                }
            }
        }
        return false;
    }

    @Test
    void componentScan() {
        R.task("component_scan", () -> {
            MvcResult r = mvc.perform(get("/status")).andReturn();
            List<String[]> all = statusControllers();
            String[] odd = all.stream().filter(c -> !c[0].replace('.', '/').equals(c[1])).findFirst().orElse(null);
            if (r.getResponse().getStatus() == 200 && odd != null) {
                R.fail("component_scan", "GET /status answers now. One thing is left: StatusController.java lies in the folder src/main/java/" + odd[1] + "/, but its package line says " + odd[0] + ". Folder and package must match, so that people find the class. Move the file, or correct the package line if it has a typing slip.", "src/main/java/" + odd[0].replace('.', '/') + "/", "src/main/java/" + odd[1] + "/");
            } else if (r.getResponse().getStatus() == 200 && !all.isEmpty() && all.stream().noneMatch(c -> scanned(c[0]))) {
                R.fail("component_scan", "GET /status answers, but StatusController is still in the package " + all.get(0)[0] + ": the app now scans that package as well. The task is to move the class below com.shop, where Spring looks by itself. Leave ShopApiApplication as it was.", "package com.shop.status;", "package " + all.get(0)[0] + ";");
            } else if (odd != null) {
                R.fail("component_scan", "GET /status still returns " + r.getResponse().getStatus() + ". The file StatusController.java is in the folder " + odd[1] + ", but its package line says " + odd[0] + ", and Spring goes by the package line.", "package " + odd[1].replace('/', '.') + ";", "package " + odd[0] + ";");
            } else if (r.getResponse().getStatus() == 200 && r.getResponse().getContentAsString().equals("ok")) {
                R.pass("component_scan", "Component scanning found StatusController: it now lives under com.shop, the package @SpringBootApplication scans.");
            } else {
                R.fail("component_scan", "GET /status still returns " + r.getResponse().getStatus() + ". Spring only scans com.shop and the packages under it: move StatusController there (and fix its package line).", "200 ok", String.valueOf(r.getResponse().getStatus()));
            }
        });
    }

    @Test
    void greetingProperty() {
        R.task("greeting_property", () -> {
            String got = mvc.perform(get("/greeting")).andReturn().getResponse().getContentAsString();
            if (got.equals(GREETING) && env.getProperty("shop.greeting") == null) {
                R.fail("greeting_property", inTheJavaCode(GREETING)
                        ? "GET /greeting gives the right text, but the text stands in the Java code. The task asks for it in application.properties: there it can change without touching the code. Put GreetingController back as it was, and add shop.greeting to the file."
                        : "GET /greeting gives the right text, but not from the property shop.greeting. Give the property exactly that name, and leave GreetingController as it was.");
            } else if (got.equals(GREETING)) {
                R.pass("greeting_property", "Spring read shop.greeting from application.properties and injected it with @Value: change the file, not the code.");
            } else if (got.equals("not set")) {
                R.fail("greeting_property", "shop.greeting is not in application.properties yet, so @Value used its default.", GREETING, got);
            } else if (got.strip().equals(GREETING)) {
                R.fail("greeting_property", "There is a space too many behind the text in application.properties. In this file a space at the end of the line belongs to the value. Remove it.");
            } else {
                R.fail("greeting_property", got.startsWith("\"") || got.startsWith("'") ? "The quotes became part of the greeting: in a .properties file, write the text without quotes." : "The greeting is not quite right.", GREETING, got);
            }
        });
    }
}
