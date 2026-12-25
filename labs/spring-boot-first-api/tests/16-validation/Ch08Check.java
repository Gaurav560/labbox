package com.shop.check;

import java.util.Arrays;
import java.util.stream.Collectors;

import com.shop.customer.CustomerController;
import com.shop.customer.NewCustomer;
import com.shop.product.NewProduct;
import com.shop.product.ProductController;
import jakarta.validation.UnexpectedTypeException;
import jakarta.validation.Valid;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.MethodArgumentNotValidException;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch08Check {
    static final String SPACES = "For @NotNull and @NotEmpty, spaces are a text like any other. @NotBlank refuses them.";
    static final String MISSING = "Most rules accept a missing value; add @NotBlank to make the field required.";

    @Autowired
    MockMvc mvc;
    @Autowired
    Validator validator;

    private record Answer(int status, Exception why) {
        /** The rules that refused the body, "name: must not be blank", or "" when it was not a rule. */
        String rules() {
            return why instanceof MethodArgumentNotValidException e
                    ? e.getFieldErrors().stream().map(f -> f.getField() + ": " + f.getDefaultMessage()).sorted().collect(Collectors.joining(", ")) : "";
        }

        /** "400", or "400 (name: must not be blank)". */
        String text() {
            return status + (rules().isEmpty() ? "" : " (" + rules() + ")");
        }
    }

    private Answer send(String url, String json) throws Exception {
        try {
            var r = mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(json)).andReturn();
            return new Answer(r.getResponse().getStatus(), r.getResolvedException());
        } catch (Exception e) {
            Throwable t = e;
            while (t.getCause() != null && !(t instanceof UnexpectedTypeException)) t = t.getCause();
            if (t instanceof UnexpectedTypeException wrong) throw new Misfit(wrong.getMessage());
            throw e;
        }
    }

    /** A rule stands on a type that it cannot check, such as @NotBlank on an int. */
    private static class Misfit extends RuntimeException {
        Misfit(String hibernate) {
            super(hibernate.replaceAll("(?s).*for constraint '(?:[a-z]+\\.)*(\\w+)' validating type '(?:[a-z]+\\.)*(\\w+)'.*for '(.*)'.*", "@$1 cannot check $3: it is not made for the type $2. Choose a rule for that type."));
        }
    }

    /** What is missing before any single rule matters: the switch in the controller, or every rule. "" when both are there. */
    private String notYet(Class<?> controller, Class<?> body) {
        boolean rules = validator.getConstraintsForClass(body).isBeanConstrained();
        boolean on = Arrays.stream(controller.getDeclaredMethods()).flatMap(m -> Arrays.stream(m.getParameters())).filter(p -> p.getType() == body)
                .anyMatch(p -> p.isAnnotationPresent(Valid.class) || p.isAnnotationPresent(Validated.class));
        String name = body.getSimpleName();
        if (!rules && !on) return name + " has no rules yet, and " + controller.getSimpleName() + " does not ask for a check.";
        if (!rules) return "The check is switched on, but " + name + " has no rules yet. They belong there, on the class that the request body is read into.";
        return on ? "" : name + " has rules, but nobody asks for a check: @Valid belongs in front of the parameter, beside @RequestBody, in " + controller.getSimpleName() + ".";
    }

    /** Every bad body must get a 400. Returns false after the first one that is accepted (and has told the learner). */
    private boolean refusesAll(String task, String url, String thing, String notYet, String[][] bad) throws Exception {
        for (String[] b : bad) {
            Answer a = send(url, b[0]);
            if (a.status() != 400) {
                R.fail(task, "A " + thing + " with " + b[1] + " was accepted (" + a.status() + "). " + (notYet.isEmpty() ? b[2] : notYet), "400", String.valueOf(a.status()));
                return false;
            }
        }
        return true;
    }

    /** A body that keeps every rule must get a 201. */
    private boolean accepts(String task, String url, String json, String message) throws Exception {
        Answer a = send(url, json);
        if (a.status() != 201) {
            R.fail(task, message + (a.rules().isEmpty() ? "" : " Yours was refused because of a rule: " + a.rules() + "."), "201", a.text());
        }
        return a.status() == 201;
    }

    private void run(String task, R.Check check) {
        R.task(task, () -> {
            try {
                check.run();
            } catch (Misfit e) {
                R.fail(task, e.getMessage());
            }
        });
    }

    @Test
    void validateProduct() {
        run("validate_product", () -> {
            String task = "validate_product";
            String[][] bad = {{"{\"name\": \"\", \"pricePaise\": 2000}", "an empty name", "An empty text is not null, so @NotNull lets it pass."},
                    {"{\"name\": \"   \", \"pricePaise\": 2000}", "a name of three spaces", SPACES},
                    {"{\"pricePaise\": 2000}", "no name at all", MISSING},
                    {"{\"name\": \"Kulfi\", \"pricePaise\": 0}", "a price of 0", "0 is not positive. Look at the rule on pricePaise."},
                    {"{\"name\": \"Kulfi\", \"pricePaise\": -5}", "a negative price", "Look at the rule on pricePaise."},
                    {"{\"name\": \"" + "x".repeat(41) + "\", \"pricePaise\": 2000}", "a 41-character name", "At most 40 characters: that is a rule about the length of the text."}};
            if (!refusesAll(task, "/products", "product", notYet(ProductController.class, NewProduct.class), bad)
                    || !accepts(task, "/products", "{\"name\": \"Kulfi\", \"pricePaise\": 2000}", "A valid product should still be created: Kulfi for 2000 paise.")
                    || !accepts(task, "/products", "{\"name\": \"" + "x".repeat(40) + "\", \"pricePaise\": 1}", "A name of exactly 40 characters and a price of 1 paisa are allowed: at most 40, and positive.")) {
                return;
            }
            // With a BindingResult parameter the method itself answers 400, but the rules have found the slip: fine too.
            if (send("/products", bad[0][0]).rules().isEmpty() && !notYet(ProductController.class, NewProduct.class).isEmpty()) {
                R.fail(task, "Bad products are refused, but not by validation rules. Write the rules as annotations on NewProduct, and switch them on with @Valid; then no method has to check by hand.");
            } else {
                R.pass(task, "Bean Validation checked the body before your method ran: bad data gets a 400 and never reaches the shop.");
            }
        });
    }

    @Test
    void validateCustomer() {
        run("validate_customer", () -> {
            String task = "validate_customer";
            String phone = "The rule for the phone is ten digits, and nothing else: no letter, no sign, no space. That is what a pattern is for.";
            String email = "Look at the rule on email: the list in this chapter has one that is made for addresses.";
            String[][] bad = {{"{\"name\": \"\", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "an empty name", "An empty text is not null, so @NotNull lets it pass."},
                    {"{\"name\": \"   \", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "a name of three spaces", SPACES},
                    {"{\"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "no name at all", MISSING},
                    {"{\"name\": \"Asha\", \"phone\": \"9876543210\"}", "no email at all", MISSING},
                    {"{\"name\": \"Asha\", \"email\": \"\", \"phone\": \"9876543210\"}", "an empty email (\"\")", "@Email accepts an empty text, and so does @NotNull. For a text that must be there, use @NotBlank."},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\"}", "no phone at all", MISSING},
                    {"{\"name\": \"Asha\", \"email\": \"not-an-email\", \"phone\": \"9876543210\"}", "an invalid email (not-an-email)", email},
                    {"{\"name\": \"Asha\", \"email\": \"@shop.in\", \"phone\": \"9876543210\"}", "an invalid email (@shop.in, nothing in front of the @)", email},
                    {"{\"name\": \"Asha\", \"email\": \"asha@\", \"phone\": \"9876543210\"}", "an invalid email (asha@, nothing behind the @)", email},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765\"}", "a 5-digit phone", "Exactly ten digits, not fewer."},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765432101\"}", "an 11-digit phone", "Exactly ten digits, not more."},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765abcde\"}", "letters in the phone (98765abcde)", phone},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"-987654321\"}", "a minus sign in the phone (-987654321)", phone},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765 4321\"}", "a space in the phone (98765 4321)", phone}};
            if (!refusesAll(task, "/customers", "customer", notYet(CustomerController.class, NewCustomer.class), bad)
                    || !accepts(task, "/customers", "{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "A valid customer should still be created: Asha, asha@shop.in, 9876543210.")
                    || !accepts(task, "/customers", "{\"name\": \"Ravi\", \"email\": \"ravi.k@mail.example.com\", \"phone\": \"9876543210\"}", "ravi.k@mail.example.com is an email address too.")
                    || !accepts(task, "/customers", "{\"name\": \"Ravi\", \"email\": \"ravi@shop.in\", \"phone\": \"1234567890\"}", "1234567890 has exactly ten digits, and the task asks for nothing more.")) {
                return;
            }
            if (send("/customers", bad[0][0]).rules().isEmpty() && !notYet(CustomerController.class, NewCustomer.class).isEmpty()) {
                R.fail(task, "Bad customers are refused, but not by validation rules. Write the rules as annotations on NewCustomer, and switch them on with @Valid.");
            } else {
                R.pass(task, "@NotBlank, @Email and @Pattern: the rules live on the record, next to the data they protect.");
            }
        });
    }
}
