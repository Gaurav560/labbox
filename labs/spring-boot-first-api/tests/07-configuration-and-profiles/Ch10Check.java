package com.shop.check;

import java.lang.reflect.Constructor;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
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

    @Test
    void shopProperties() {
        R.task("shop_properties", () -> {
            String body;
            try {
                body = mvc.perform(get("/shop/info")).andReturn().getResponse().getContentAsString();
            } catch (Exception e) {
                R.fail("shop_properties", "GET /shop/info fails, because the name in ShopProperties is still empty (null). Either application.yml has no shop settings yet, or the prefix on the record does not match them.", WANT, "500");
                return;
            }
            Map<?, ?> info = new JsonMapper().readValue(body, Map.class);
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
            Constructor<?> record = props.getDeclaredConstructor(String.class, int.class);
            record.setAccessible(true);
            withProps.setAccessible(true);
            Object other = withProps.newInstance(record.newInstance("Test shop", 700));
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
