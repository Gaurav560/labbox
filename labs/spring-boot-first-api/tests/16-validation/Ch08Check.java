package com.shop.check;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.MethodArgumentNotValidException;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringBootTest
@AutoConfigureMockMvc
class Ch08Check {
    @Autowired
    MockMvc mvc;

    int send(String url, String json) throws Exception {
        return mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(json)).andReturn().getResponse().getStatus();
    }

    /** true when the 400 comes from the rules on the record, not from an if in the controller. */
    boolean refusedByRules(String url, String json) throws Exception {
        return mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(json)).andReturn()
                .getResolvedException() instanceof MethodArgumentNotValidException;
    }

    @Test
    void validateProduct() {
        R.task("validate_product", () -> {
            String[][] bad = {{"{\"name\": \"\", \"pricePaise\": 2000}", "an empty name"},
                    {"{\"name\": \"   \", \"pricePaise\": 2000}", "a name of three spaces"},
                    {"{\"pricePaise\": 2000}", "no name at all"},
                    {"{\"name\": \"Kulfi\", \"pricePaise\": 0}", "a price of 0"},
                    {"{\"name\": \"Kulfi\", \"pricePaise\": -5}", "a negative price"},
                    {"{\"name\": \"" + "x".repeat(41) + "\", \"pricePaise\": 2000}", "a 41-character name"}};
            for (String[] b : bad) {
                int code = send("/products", b[0]);
                if (code != 400) {
                    R.fail("validate_product", "A product with " + b[1] + " was accepted (" + code + "). Add the constraints to NewProduct and @Valid before @RequestBody.", "400", String.valueOf(code));
                    return;
                }
            }
            int ok = send("/products", "{\"name\": \"Kulfi\", \"pricePaise\": 2000}");
            int edge = send("/products", "{\"name\": \"" + "x".repeat(40) + "\", \"pricePaise\": 1}");
            if (ok != 201) {
                R.fail("validate_product", "A valid product should still be created.", "201", String.valueOf(ok));
            } else if (edge != 201) {
                R.fail("validate_product", "A name of exactly 40 characters and a price of 1 paisa are allowed: at most 40, and positive.", "201", String.valueOf(edge));
            } else if (!refusedByRules("/products", bad[0][0])) {
                R.fail("validate_product", "Bad products are refused, but not by validation rules. Write the rules as annotations on NewProduct, and switch them on with @Valid; then no method has to check by hand.");
            } else {
                R.pass("validate_product", "Bean Validation checked the body before your method ran: bad data gets a 400 and never reaches the shop.");
            }
        });
    }

    @Test
    void validateCustomer() {
        R.task("validate_customer", () -> {
            String[][] bad = {{"{\"name\": \"\", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "an empty name"},
                    {"{\"name\": \"   \", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}", "a name of three spaces"},
                    {"{\"name\": \"Asha\", \"phone\": \"9876543210\"}", "no email at all"},
                    {"{\"name\": \"Asha\", \"email\": \"\", \"phone\": \"9876543210\"}", "an empty email (\"\")"},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\"}", "no phone at all"},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765432101\"}", "an 11-digit phone"},
                    {"{\"name\": \"Asha\", \"email\": \"not-an-email\", \"phone\": \"9876543210\"}", "an invalid email"},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765\"}", "a 5-digit phone"},
                    {"{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"98765abcde\"}", "letters in the phone"}};
            for (String[] b : bad) {
                int code = send("/customers", b[0]);
                if (code != 400) {
                    String help = b[1].startsWith("no ") ? " Most rules accept a missing value; add @NotBlank to make the field required."
                            : b[1].contains("spaces") ? " For @NotNull and @NotEmpty, spaces are a text like any other. @NotBlank refuses them."
                            : b[1].startsWith("an empty email") ? " @Email accepts an empty text, and so does @NotNull. For a text that must be there, use @NotBlank."
                            : " Look at the rules on NewCustomer, and at @Valid in CustomerController.";
                    R.fail("validate_customer", "A customer with " + b[1] + " was accepted (" + code + ")." + help, "400", String.valueOf(code));
                    return;
                }
            }
            int ok = send("/customers", "{\"name\": \"Asha\", \"email\": \"asha@shop.in\", \"phone\": \"9876543210\"}");
            if (ok != 201) {
                R.fail("validate_customer", "A valid customer should still be created.", "201", String.valueOf(ok));
            } else if (!refusedByRules("/customers", bad[0][0])) {
                R.fail("validate_customer", "Bad customers are refused, but not by validation rules. Write the rules as annotations on NewCustomer, and switch them on with @Valid.");
            } else {
                R.pass("validate_customer", "@NotBlank, @Email and @Pattern: the rules live on the record, next to the data they protect.");
            }
        });
    }
}
