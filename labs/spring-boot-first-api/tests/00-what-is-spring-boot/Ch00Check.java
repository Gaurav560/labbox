package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class Ch00Check {
    static final String PROPERTY = "spring.application.name";

    @Value("${spring.application.name:}")
    String name;

    @Test
    void appName() {
        R.task("app_name", () -> {
            if ("shop-api".equals(name)) {
                R.pass("app_name", "Your first setting: Spring read it when the app started, and the app is now called shop-api.");
            } else if (name.isBlank()) {
                R.fail("app_name", Props.slip(PROPERTY, "shop-api"), "shop-api", "(not set)");
            } else {
                String odd = Props.odd(PROPERTY, "shop-api", name);
                R.fail("app_name", odd != null ? odd : "The name is not quite right (both values are shown in quotes, so that you can see every character).", "\"shop-api\"", "\"" + name + "\"");
            }
        });
    }
}
