package com.shop.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("prod")
class Ch10ProdCheck {
    @Autowired
    MockMvc mvc;

    /** A settings file for production that Spring does not read, because of its name or its folder; or null. */
    static Path unread() throws Exception {
        try (var files = Files.walk(Path.of("."))) {
            return files.filter(p -> !p.startsWith("./target"))
                    .filter(p -> p.getFileName().toString().matches("(?i)application.*prod.*\\.(ya?ml|properties)"))
                    .filter(p -> !p.toString().matches("\\./src/main/resources/(config/)?application-prod\\.(ya?ml|properties)"))
                    .findFirst().orElse(null);
        }
    }

    static boolean inResources() throws Exception {
        try (var files = Files.walk(Path.of("src/main/resources"))) {
            return files.anyMatch(p -> p.getFileName().toString().matches("application-prod\\.(ya?ml|properties)"));
        }
    }

    @Test
    void prodProfile() {
        R.task("prod_profile", () -> {
            String body;
            try {
                body = mvc.perform(get("/shop/info")).andReturn().getResponse().getContentAsString();
            } catch (Exception e) {
                R.fail("prod_profile", "GET /shop/info fails, because the name in ShopProperties is still empty (null). First make the first task of this chapter pass.");
                return;
            }
            Path unread = unread();
            if (!body.contains("production") && unread != null) {
                R.fail("prod_profile", "Spring does not read your file " + unread.toString().substring(2) + ". The name must be application- plus the profile name, and the file must lie next to application.yml.", "src/main/resources/application-prod.yml", unread.toString().substring(2));
                return;
            }
            if (body.contains("production") && unread != null && !inResources()) {
                R.fail("prod_profile", "Your file " + unread.toString().substring(2) + " works only as long as you start the app from this folder, because Spring also reads files that lie there. It is not in the jar. Move it next to application.yml.", "src/main/resources/application-prod.yml", unread.toString().substring(2));
                return;
            }
            Map<?, ?> info = new JsonMapper().readValue(body, Map.class);
            if (!"Shop API (production)".equals(info.get("name")) || !Integer.valueOf(100000).equals(info.get("freeDeliveryAbovePaise"))) {
                R.fail("prod_profile", "With the prod profile active, the shop settings should come from application-prod.yml.", "{\"name\":\"Shop API (production)\",\"freeDeliveryAbovePaise\":100000}", body);
            } else {
                R.pass("prod_profile", "Same code, different settings: the prod profile layered application-prod.yml over application.yml.");
            }
        });
    }
}
