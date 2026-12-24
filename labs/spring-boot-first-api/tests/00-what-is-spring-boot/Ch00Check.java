package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class Ch00Check {
    @Value("${spring.application.name:}")
    String name;

    @Test
    void appName() {
        R.task("app_name", () -> {
            if ("shop-api".equals(name)) {
                R.pass("app_name", "Your first setting: Spring read application.properties when the app started, and the app is now called shop-api.");
            } else if (name.isEmpty()) {
                R.fail("app_name", "spring.application.name is not set yet. Add the line spring.application.name=shop-api to application.properties.", "shop-api", "(not set)");
            } else if ("shop-api".equals(name.strip())) {
                R.fail("app_name", "The name is right, but there is a space after it, and Spring keeps that space as part of the name. End the line right after shop-api.", "\"shop-api\"", "\"" + name + "\"");
            } else if ("shop-api".equals(name.strip().replaceAll("^[\"']|[\"']$", ""))) {
                R.fail("app_name", "In a .properties file the quotes become part of the name. Write shop-api without quotes.", "shop-api", name);
            } else {
                R.fail("app_name", "The name is not quite right (both values are shown in quotes, so that you can see every character).", "\"shop-api\"", "\"" + name + "\"");
            }
        });
    }
}
