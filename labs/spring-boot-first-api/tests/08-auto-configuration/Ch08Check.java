package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.servlet.MockMvc;

import com.shopkit.greeting.FestivalBanner;
import com.shopkit.greeting.Greeter;
import com.shopkit.greeting.GreetingAutoConfiguration;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch08Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    ApplicationContext ctx;

    /** ShopKit's auto-configuration on its own, the way Spring Boot tests its own auto-configurations. */
    final ApplicationContextRunner shopkit = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(GreetingAutoConfiguration.class));

    /** Is there a bean of this type in such an app? */
    static boolean has(Class<?> type, ApplicationContextRunner app) {
        boolean[] there = new boolean[1];
        app.run(kit -> there[0] = kit.getStartupFailure() == null && !kit.getBeansOfType(type).isEmpty());
        return there[0];
    }

    static boolean banner(ApplicationContextRunner app) {
        return has(FestivalBanner.class, app);
    }

    /** The other condition on the whole class: without the festival, ShopKit's greeter is gone as well. */
    boolean propertyOnTheClass() {
        return has(Greeter.class, shopkit.withPropertyValues("shop.festival.enabled=true")) && !has(Greeter.class, shopkit.withPropertyValues("shop.festival.enabled=false"));
    }

    /** A condition on the whole class: as soon as the app has a Greeter of its own, the banner is gone as well. */
    boolean conditionOnTheClass() {
        ApplicationContextRunner festival = shopkit.withPropertyValues("shop.festival.enabled=true");
        return banner(festival) && !banner(festival.withBean("ownGreeter", Greeter.class, () -> new Greeter("Namaste")));
    }

    @Test
    void backsOff() {
        R.task("backs_off", () -> {
            String body = mvc.perform(get("/greeting")).andReturn().getResponse().getContentAsString();
            String[] alone = new String[1];
            shopkit.run(kit -> alone[0] = kit.getBeansOfType(Greeter.class).size() == 1 ? kit.getBean(Greeter.class).greet() : "none");
            if (!body.equals("Welcome to the Shop API")) {
                R.fail("backs_off", "GET /greeting should use the shop's own Greeter.", "Welcome to the Shop API", body);
            } else if (ctx.getBeansOfType(Greeter.class).size() > 1) {
                R.fail("backs_off", "GET /greeting answers with the shop's own greeting, but ShopKit's default greeter was created as well. It should not exist at all when the shop has its own. Put the condition on the method defaultGreeter.", "1 Greeter bean", ctx.getBeansOfType(Greeter.class).size() + " Greeter beans");
            } else if (propertyOnTheClass()) {
                R.fail("backs_off", "ShopKit gives its default greeter only while the festival is on, because the condition on the property stands on the whole class GreetingAutoConfiguration. Put that condition on the method festivalBanner.");
            } else if (!"Hello from ShopKit".equals(alone[0])) {
                R.fail("backs_off", "In an app with no Greeter of its own, ShopKit should still give its default one.", "Hello from ShopKit", alone[0]);
            } else if (conditionOnTheClass()) {
                R.fail("backs_off", "The default greeter steps aside, but the condition stands on the whole class GreetingAutoConfiguration. So an app with its own Greeter loses everything else of ShopKit too, also the festival banner of the next task. Put the condition on the method defaultGreeter.");
            } else {
                R.pass("backs_off", "ShopKit's Greeter steps aside when the app defines one, and fills in when it does not: exactly how Spring Boot's own defaults behave.");
            }
        });
    }

    @Test
    void onProperty() {
        R.task("on_property", () -> {
            boolean off = banner(shopkit.withPropertyValues("shop.festival.enabled=false"));
            boolean unset = banner(shopkit);
            boolean on = banner(shopkit.withPropertyValues("shop.festival.enabled=true"));
            boolean later = banner(shopkit.withPropertyValues("shop.festival.enabled=later"));
            String setting = ctx.getEnvironment().getProperty("shop.festival.enabled");
            String body = mvc.perform(get("/banner")).andReturn().getResponse().getContentAsString();
            if (propertyOnTheClass()) {
                R.fail("on_property", "With the festival switched off, ShopKit's default greeter is gone as well: the condition stands on the whole class GreetingAutoConfiguration. Put it on the method festivalBanner.");
            } else if (off || unset) {
                R.fail("on_property", "The banner bean is created even when shop.festival.enabled is false or not set. Make it conditional on that property.");
            } else if (!on) {
                R.fail("on_property", "With shop.festival.enabled=true there should be a banner bean, but there is none. Check the prefix, name and havingValue.");
            } else if (later) {
                R.fail("on_property", "With shop.festival.enabled=later the banner appears as well. Without havingValue, every value except false counts. The banner should exist only for the value true.");
            } else if (!body.startsWith("Diwali") && "true".equalsIgnoreCase(setting)) {
                R.fail("on_property", "shop.festival.enabled is true in this app, and still it has no banner. Another condition keeps it out: does one stand on the whole class GreetingAutoConfiguration? Each condition belongs on its own method.", "Diwali sale: 20% off sweets!", body);
            } else if (!body.startsWith("Diwali") && setting != null && "true".equalsIgnoreCase(setting.strip())) {
                R.fail("on_property", "There is a space too many behind true in application.properties. In this file a space at the end of the line belongs to the value. Remove it.");
            } else if (!body.startsWith("Diwali")) {
                R.fail("on_property", "The banner is conditional now, but this app has not switched the festival on. Set the property in application.properties.", "Diwali sale: 20% off sweets!", body);
            } else {
                R.pass("on_property", "A setting decides whether a bean exists at all: that is how one property switches whole Spring Boot features on and off.");
            }
        });
    }
}
