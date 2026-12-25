package com.shop.check;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.lang.reflect.Constructor;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.boot.context.properties.source.MapConfigurationPropertySource;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch10Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    static final String WANT = "{\"name\":\"Shop API\",\"freeDeliveryAbovePaise\":50000}";

    /** Why the name in ShopProperties is still empty. */
    private String whyEmpty() throws IOException {
        if (ctx.getEnvironment().getProperty("free-delivery-above-paise") != null) {
            return "application.yml has the two settings, but not below shop: as long as they begin at the left edge, they do not belong to it. Indent both by two spaces.";
        }
        if (ctx.getEnvironment().getProperty("spring.shop.name") != null) {
            return "application.yml has the two settings, but shop: is indented, so all of it belongs to spring:. Let shop: begin at the left edge, like spring:.";
        }
        if (ctx.getEnvironment().getProperty("shop.name") == null) {
            Path yml = Path.of("src/main/resources/application.yml");
            boolean comment = Files.exists(yml) && Files.readString(yml).lines().anyMatch(l -> l.matches("\\s*#\\s*shop:\\s*"));
            return "application.yml has no shop.name yet." + (comment ? " The line shop: still begins with #, so YAML skips it. Take the # away from your settings." : "");
        }
        return "application.yml has shop.name, so look at the record: its prefix is the word in front of the dot.";
    }

    @Test
    void shopProperties() {
        R.task("shop_properties", () -> {
            String body;
            try {
                body = mvc.perform(get("/shop/info")).andReturn().getResponse().getContentAsString();
            } catch (Exception e) {
                if (!(NestedExceptionUtils.getMostSpecificCause(e) instanceof NullPointerException)) {
                    throw e;
                }
                R.fail("shop_properties", "GET /shop/info fails, because the name in ShopProperties is still empty (null). " + whyEmpty(), WANT, "500");
                return;
            }
            Map<?, ?> info = new JsonMapper().readValue(body, Map.class);
            if (ctx.getEnvironment().matchesProfiles("prod")) {
                R.fail("shop_properties", "The app starts with the profile prod, although nobody asked for it: spring.profiles.active stands in a settings file. Take it out. Production switches the profile on from outside, with --spring.profiles.active=prod.", WANT, body);
                return;
            }
            if (info.containsKey("name") && info.get("name") == null) {
                R.fail("shop_properties", "GET /shop/info answers, but the name in ShopProperties is still empty (null). " + whyEmpty(), WANT, body);
                return;
            }
            if (!"Shop API".equals(info.get("name")) || !Integer.valueOf(50000).equals(info.get("freeDeliveryAbovePaise"))) {
                R.fail("shop_properties", "GET /shop/info should show the values from application.yml, read through ShopProperties.", WANT, body);
                return;
            }
            // The same controller with other settings: only code that uses the injected record can know them.
            Object controller = ctx.getBean("shopInfoController");
            Class<?> props = Class.forName(controller.getClass().getPackageName() + ".ShopProperties");
            Constructor<?> withProps = null;
            for (Constructor<?> c : controller.getClass().getDeclaredConstructors()) {
                if (c.getParameterCount() == 1 && c.getParameterTypes()[0] == props) {
                    withProps = c;
                }
            }
            if (withProps == null) {
                R.fail("shop_properties", "GET /shop/info shows the right values, but ShopInfoController does not get them from ShopProperties: its constructor should take a ShopProperties.");
                return;
            }
            // Bound as Spring Boot binds it, so a record and a class with setters both work.
            Object test = new Binder(new MapConfigurationPropertySource(Map.of("shop.name", "Test shop", "shop.free-delivery-above-paise", 700))).bind("shop", Bindable.of(props)).get();
            withProps.setAccessible(true);
            Object other = withProps.newInstance(test);
            Map<?, ?> second = new JsonMapper().readValue(MockMvcBuilders.standaloneSetup(other).build()
                    .perform(get("/shop/info")).andReturn().getResponse().getContentAsString(), Map.class);
            if ("Test shop".equals(second.get("name")) && Integer.valueOf(700).equals(second.get("freeDeliveryAbovePaise"))) {
                R.pass("shop_properties", "@ConfigurationProperties bound shop.* to a typed record, and free-delivery-above-paise matched freeDeliveryAbovePaise by itself.");
            } else {
                R.fail("shop_properties", "We gave your controller other settings, the name Test shop and 700 paise. GET /shop/info should then answer with those: read both values from the ShopProperties of the constructor.", "Test shop, 700", second.get("name") + ", " + second.get("freeDeliveryAbovePaise"));
            }
        });
    }
}
