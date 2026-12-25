package com.shop.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.core.env.ConfigurableEnvironment;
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
    @Autowired
    ConfigurableEnvironment env;
    @Autowired
    ApplicationContext ctx;

    /** Has Spring found this setting in the file for production, and not only in application.yml? */
    boolean prodFileSets(String name) {
        return env.getPropertySources().stream().anyMatch(s -> s.getName().contains("application-prod") && s.containsProperty(name));
    }

    /** Does this file, in the part that is read without any profile, set this name to a value with this piece in it? */
    boolean setIn(String file, String name, String... piece) {
        return env.getPropertySources().stream().filter(s -> s.getName().contains("[" + file + "]") && !s.getName().matches(".*document #[1-9].*"))
                .anyMatch(s -> s.containsProperty(name) && (piece.length == 0 || String.valueOf(s.getProperty(name)).contains(piece[0])));
    }

    /** A settings file for production that Spring does not read, because of its name or its folder; or null. */
    static Path unread() throws Exception {
        try (var files = Files.walk(Path.of("."))) {
            return files.filter(p -> !p.startsWith("./target"))
                    .filter(p -> p.getFileName().toString().matches("(?i)application.*prod.*\\.(ya?ml|properties)(\\..*)?"))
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
                if (!(NestedExceptionUtils.getMostSpecificCause(e) instanceof NullPointerException)) {
                    throw e;
                }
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
            if (setIn("application.yml", "spring.profiles.active")) {
                R.fail("prod_profile", "application.yml switches the profile prod on by itself (spring.profiles.active), so every start is production, also the one on your own computer. Take that line out. The profile is switched on from outside, with --spring.profiles.active=prod.");
                return;
            }
            if (body.contains("production") && setIn("application.yml", "shop.name", "production")) {
                R.fail("prod_profile", "The production values stand in application.yml itself, so every start gets them. They belong in a file that only the profile prod reads: application-prod.yml, next to application.yml, which keeps the values of the first task.");
                return;
            }
            String want = "{\"name\":\"Shop API (production)\",\"freeDeliveryAbovePaise\":100000}";
            if (inResources() && !prodFileSets("shop.name") && !body.contains("production")) {
                R.fail("prod_profile", "Spring reads application-prod.yml, but finds no shop.name in it. The two settings belong to shop: they stand below a line with shop: and are indented, as in application.yml.", want, body);
                return;
            }
            Map<?, ?> info = new JsonMapper().readValue(body, Map.class);
            if (info.containsKey("name") && info.get("name") == null) {
                R.fail("prod_profile", "The name in ShopProperties is still empty (null). First make the first task of this chapter pass.");
                return;
            }
            if (!"Shop API (production)".equals(info.get("name")) || !Integer.valueOf(100000).equals(info.get("freeDeliveryAbovePaise"))) {
                R.fail("prod_profile", "With the prod profile active, the shop settings should come from application-prod.yml." + Ch10Check.slipInTheKey(ctx), want, body);
            } else {
                R.pass("prod_profile", "Same code, different settings: the prod profile layered application-prod.yml over application.yml.");
            }
        });
    }
}
