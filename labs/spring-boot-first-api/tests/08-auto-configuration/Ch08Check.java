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

    /** Is there a bean of this type in such an app? (By its name: a method that gives back null still makes a bean, an empty one.) */
    static boolean has(Class<?> type, ApplicationContextRunner app) {
        boolean[] there = new boolean[1];
        app.run(kit -> there[0] = kit.getStartupFailure() == null && kit.getBeanNamesForType(type).length > 0);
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

    /** How many greeters are there in an app that has one of its own, with this name? */
    int greetersBeside(String own) {
        int[] many = new int[1];
        shopkit.withBean(own, Greeter.class, () -> new Greeter("Namaste")).run(kit -> many[0] = kit.getStartupFailure() == null ? kit.getBeanNamesForType(Greeter.class).length : -1);
        return many[0];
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
            } else if (greetersBeside("ownGreeter") != 1) {
                R.fail("backs_off", "This shop gets one greeter. But we tried ShopKit in another app that has a Greeter of its own, called ownGreeter, and there the default was created as well. The condition should look for any bean of the type Greeter: then the name does not matter.", "1 Greeter bean", greetersBeside("ownGreeter") + " Greeter beans");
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
            } else if (off && !on) {
                R.fail("on_property", "The condition is the wrong way round: with shop.festival.enabled=false the banner is there, and with true it is gone. Look at havingValue.");
            } else if (off || unset) {
                R.fail("on_property", "The banner bean is created even when shop.festival.enabled is false or not set. Make it conditional on that property.");
            } else if (!on) {
                R.fail("on_property", "With shop.festival.enabled=true there should be a banner bean, but there is none. Check the prefix, name and havingValue.");
            } else if (later) {
                R.fail("on_property", "With shop.festival.enabled=later the banner appears as well. Without havingValue, every value except false counts. The banner should exist only for the value true.");
            } else if (!body.startsWith("Diwali") && !body.equals("No festival today")) {
                R.fail("on_property", "The banner is there, but its words are other ones now. Leave the text as it was: only the condition is new.", "Diwali sale: 20% off sweets!", body);
            } else if (!body.startsWith("Diwali") && "true".equalsIgnoreCase(setting)) {
                R.fail("on_property", "shop.festival.enabled is true in this app, and still it has no banner. Another condition keeps it out: does one stand on the whole class GreetingAutoConfiguration? Each condition belongs on its own method.", "Diwali sale: 20% off sweets!", body);
            } else if (!body.startsWith("Diwali") && setting != null && "true".equalsIgnoreCase(setting.strip())) {
                R.fail("on_property", "There is a space too many behind true in application.properties. In this file a space at the end of the line belongs to the value. Remove it.");
            } else if (!body.startsWith("Diwali")) {
                String why = setting == null ? Props.slip("shop.festival.enabled", "enabled") : Props.odd("shop.festival.enabled", "true", setting);
                R.fail("on_property", "The banner is conditional now, but this app has not switched the festival on. " + (why == null ? "The setting must be true, and it is " + setting + "." : why), "Diwali sale: 20% off sweets!", body);
            } else {
                R.pass("on_property", "A setting decides whether a bean exists at all: that is how one property switches whole Spring Boot features on and off.");
            }
        });
    }
}
