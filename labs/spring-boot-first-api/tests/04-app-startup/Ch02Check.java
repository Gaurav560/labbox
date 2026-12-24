package com.shop.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch02Check {
    @Autowired
    MockMvc mvc;

    /** {package, folder} of a StatusController.java whose folder does not follow its package line, or null. */
    static String[] wrongFolder() throws Exception {
        Path root = Path.of("src/main/java");
        try (var files = Files.walk(root)) {
            for (Path p : files.filter(f -> f.getFileName().toString().equals("StatusController.java")).toList()) {
                var m = Pattern.compile("(?m)^\\s*package\\s+([\\w.]+)\\s*;").matcher(Files.readString(p));
                Path parent = root.relativize(p).getParent();
                String folder = parent == null ? "" : parent.toString();
                if (m.find() && !m.group(1).replace('.', '/').equals(folder)) {
                    return new String[] {m.group(1), folder};
                }
            }
        }
        return null;
    }

    @Test
    void componentScan() {
        R.task("component_scan", () -> {
            MvcResult r = mvc.perform(get("/status")).andReturn();
            String[] odd = wrongFolder();
            if (r.getResponse().getStatus() == 200 && odd != null) {
                R.fail("component_scan", "GET /status answers now, because the package line is right. One thing is left: the file StatusController.java is still in src/main/java/" + odd[1] + "/. Move it to the folder that follows its package, so that people find it.", "src/main/java/" + odd[0].replace('.', '/') + "/", "src/main/java/" + odd[1] + "/");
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
            if (got.equals("Welcome to the Shop API")) {
                R.pass("greeting_property", "Spring read shop.greeting from application.properties and injected it with @Value: change the file, not the code.");
            } else if (got.equals("not set")) {
                R.fail("greeting_property", "shop.greeting is not in application.properties yet, so @Value used its default.", "Welcome to the Shop API", got);
            } else {
                R.fail("greeting_property", got.startsWith("\"") || got.startsWith("'") ? "The quotes became part of the greeting: in a .properties file, write the text without quotes." : "The greeting is not quite right.", "Welcome to the Shop API", got);
            }
        });
    }
}
