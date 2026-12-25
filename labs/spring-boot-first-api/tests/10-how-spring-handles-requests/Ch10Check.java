package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.shop.cart.CartController;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
@DirtiesContext
class Ch10Check {
    @Autowired
    MockMvc mvc;

    @Test
    void classPrefix() {
        R.task("class_prefix", () -> {
            int versioned = mvc.perform(get("/api/v1/cart")).andReturn().getResponse().getStatus();
            int added = mvc.perform(post("/api/v1/cart/items/kulfi")).andReturn().getResponse().getStatus();
            int old = mvc.perform(get("/cart")).andReturn().getResponse().getStatus();
            int twice = mvc.perform(get("/api/v1/api/v1/cart")).andReturn().getResponse().getStatus();
            RestController rest = CartController.class.getAnnotation(RestController.class);
            RequestMapping onClass = AnnotatedElementUtils.findMergedAnnotation(CartController.class, RequestMapping.class);
            if (twice == 200) {
                R.fail("class_prefix", "GET /api/v1/api/v1/cart answers: the prefix is there twice, once on the class and once more in a method's path. Leave the method paths as they were.", "/api/v1/cart", "/api/v1/api/v1/cart");
            } else if (versioned != 200 && rest != null && rest.value().contains("/")) {
                R.fail("class_prefix", "@RestController(\"" + rest.value() + "\") only gives the bean a name; it changes no path. The prefix goes into its own annotation on the class: @RequestMapping.", "200 for GET /api/v1/cart", String.valueOf(versioned));
            } else if (versioned != 200 || added != 200) {
                R.fail("class_prefix", "GET /api/v1/cart and POST /api/v1/cart/items/kulfi should both work: put the /api/v1 prefix on the class.", "200 and 200", versioned + " and " + added);
            } else if (old != 404) {
                R.fail("class_prefix", "GET /cart still answers: the old path should be gone once the prefix is on the class.", "404", String.valueOf(old));
            } else if (mvc.perform(get("/api/v9/cart")).andReturn().getResponse().getStatus() != 404) {
                R.fail("class_prefix", "GET /api/v1/cart works, but so does /api/v9/cart, a version that does not exist. The prefix is the fixed text /api/v1.", "404 for GET /api/v9/cart", "200");
            } else if (onClass == null || onClass.path().length == 0) {
                R.fail("class_prefix", "The new paths work, but the prefix is written in every method. Write it once, on the class, and leave the method paths /cart and /cart/items/{item}: then the next endpoint gets it for free.", "@RequestMapping on the class", "no @RequestMapping on CartController");
            } else {
                R.pass("class_prefix", "One @RequestMapping on the class, and every endpoint below it moved under /api/v1.");
            }
        });
    }

    @Test
    void methodRouting() {
        R.task("method_routing", () -> {
            // The cart lives at /api/v1/cart, or still at /cart when the first task is not done yet: this task is about DELETE.
            String cart = mvc.perform(get("/api/v1/cart")).andReturn().getResponse().getStatus() == 200 ? "/api/v1/cart" : "/cart";
            mvc.perform(post(cart + "/items/samosa")).andReturn();
            String full = mvc.perform(get(cart)).andReturn().getResponse().getContentAsString();
            var del = mvc.perform(delete(cart)).andReturn().getResponse();
            String answer = del.getContentAsString();
            String after = mvc.perform(get(cart)).andReturn().getResponse().getContentAsString();
            if (del.getStatus() == 404) {
                R.fail("method_routing", "Neither /api/v1/cart nor /cart is mapped now. First bring the paths of this class in order: the prefix on the class, and /cart on the method.", "200", "404");
            } else if (!full.contains("samosa")) {
                R.fail("method_routing", "We put a samosa into the cart, and then GET " + cart + " did not show it. Looking into the cart must not empty it: only DELETE does that.", "[\"samosa\"]", full);
            } else if (del.getStatus() == 405 && mvc.perform(delete("/api/v1/api/v1/cart")).andReturn().getResponse().getStatus() != 404) {
                R.fail("method_routing", "Your method for DELETE answers at /api/v1/api/v1/cart: the prefix is there twice. The class adds /api/v1 already, so the method needs only the path that the GET method has.", "DELETE /api/v1/cart", "DELETE /api/v1/api/v1/cart");
            } else if (del.getStatus() == 405) {
                R.fail("method_routing", "DELETE " + cart + " answers 405 Method Not Allowed: the path exists for GET, but no method handles DELETE yet.", "200", "405");
            } else if (del.getStatus() != 200 || !"[]".equals(after)) {
                R.fail("method_routing", "DELETE " + cart + " should empty the cart.", "200, then GET answers []", del.getStatus() + ", then GET answers " + after);
            } else if (!"[]".equals(answer)) {
                R.fail("method_routing", "The cart is empty now, but the answer to DELETE should be the emptied list itself. Return it from the method, as cart() does.", "[]", answer.isEmpty() ? "an empty answer" : answer);
            } else {
                R.pass("method_routing", "Same path, different methods, different Java methods: Spring routes on the method and the path together.");
            }
        });
    }
}
