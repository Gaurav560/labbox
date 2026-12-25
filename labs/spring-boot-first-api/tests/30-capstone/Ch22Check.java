package com.shop.check;

import java.net.URI;
import java.util.List;
import java.util.Map;

import com.shop.checkout.CheckoutRequest;
import com.shop.checkout.OutOfStockException;
import jakarta.servlet.ServletException;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** open-in-view stays off here, whatever the project says: with it on, a checkout without a transaction looks fine. */
@SpringBootTest(properties = "spring.jpa.open-in-view=false")
@AutoConfigureMockMvc
class Ch22Check {
    @Autowired
    MockMvc mvc;
    @Autowired
    JdbcTemplate db;
    @Autowired
    Validator validator;
    final JsonMapper json = new JsonMapper();

    /** One line of an order. */
    private record Line(String sku, int quantity) {
    }

    /** What the shop answers. An exception that nobody handles is what a customer sees as 500. */
    private record Answer(int status, String location, String type, String body, Map<?, ?> fields, Throwable thrown) {
        String text() {
            if (thrown != null) {
                return status + " (" + thrown.getClass().getSimpleName() + ": " + String.valueOf(thrown.getMessage()).lines().findFirst().orElse("") + ")";
            }
            return status + (body.isEmpty() ? " with an empty body" : " " + body);
        }

        boolean problem(int code, String title) {
            return status == code && title.equals(fields.get("title")) && type.startsWith("application/problem+json");
        }
    }

    private Answer answer(org.springframework.test.web.servlet.RequestBuilder request) throws Exception {
        try {
            var response = mvc.perform(request).andReturn().getResponse();
            String body = response.getContentAsString();
            Map<?, ?> fields = body.startsWith("{") ? json.readValue(body, Map.class) : Map.of();
            return new Answer(response.getStatus(), response.getHeader("Location"), String.valueOf(response.getContentType()), body, fields, null);
        } catch (ServletException e) {
            return new Answer(500, null, "", "", Map.of(), e.getCause() == null ? e : e.getCause());
        }
    }

    private Answer checkout(String email, Line... lines) throws Exception {
        String body = json.writeValueAsString(Map.of("customerEmail", email, "items", List.of(lines)));
        return answer(post("/checkout").contentType(MediaType.APPLICATION_JSON).content(body));
    }

    /** Every check starts with the shelf of the lesson: 10 kulfis, 1 samosa, 5 custards. */
    private void fillShelf() {
        shelf("KUL-1", "Mango kulfi", 2000, 10);
        shelf("SAM-1", "Samosa", 1800, 1);
        shelf("CUS-1", "Fruit custard", 3000, 5);
        db.update("DELETE FROM stock_item WHERE sku IN ('NOPE', 'KAC-1')");
    }

    private void shelf(String sku, String name, int pricePaise, int quantity) {
        db.update("MERGE INTO stock_item (sku, name, price_paise, quantity) KEY (sku) VALUES (?, ?, ?, ?)", sku, name, pricePaise, quantity);
    }

    private int left(String sku) {
        return db.queryForObject("SELECT quantity FROM stock_item WHERE sku = ?", Integer.class, sku);
    }

    private int orders() {
        return db.queryForObject("SELECT count(*) FROM orders", Integer.class);
    }

    /** The path of an address that a client can use, whole or only the path; or "". */
    private static String path(String location) {
        try {
            URI address = URI.create(String.valueOf(location));
            return address.getScheme() == null || address.getScheme().matches("https?") ? String.valueOf(address.getPath()) : "";
        } catch (IllegalArgumentException e) {
            return "";
        }
    }

    /** What is wrong with the first answer before anybody looks at the order itself; or null. */
    private static String wrongAnswer(Answer a) {
        if (a.thrown() != null) {
            return "An order for 2 kulfis and 1 custard got no answer: " + R.stopped(a.thrown()) + ".";
        }
        if (a.status() == 400) {
            return "This order keeps every rule, and the answer was 400. Does Spring read the JSON at all? The parameter needs @RequestBody for that (chapter 12).";
        }
        if (a.status() != 201) {
            return "A new order was made, so the answer should be 201 Created, with a Location, not " + a.status() + " (chapter 13).";
        }
        if (a.location() == null) {
            return "The status is right. A 201 also needs a Location header with the address of the new order: /orders/, and then its id.";
        }
        if (a.location().endsWith("/null")) {
            return "The order in your answer has no id yet. An order gets its id when it is saved in the database: does checkout save it, and return what the repository gives back?";
        }
        return path(a.location()).matches("/orders/[0-9]+") ? null
                : "The Location should be the address where GET finds the new order: /orders/, and then its id.";
    }

    @Test
    void checkoutHappyPath() {
        R.task("checkout", () -> {
            String task = "checkout";
            fillShelf();
            int before = orders();
            Answer first = checkout("asha@shop.in", new Line("KUL-1", 2), new Line("CUS-1", 1));
            if (first.status() == 404 || first.status() == 405) {
                R.fail(task, "POST /checkout is not mapped yet.", "201", String.valueOf(first.status()));
                return;
            }
            if (first.thrown() instanceof UnsupportedOperationException) {
                R.fail(task, "POST /checkout calls the service, but the service is still the starter's: write CheckoutService.checkout.", "201", first.text());
                return;
            }
            String wrong = wrongAnswer(first);
            if (wrong != null) {
                R.fail(task, wrong, "201, Location /orders/1", first.text() + (first.thrown() == null ? ", Location " + (first.location() == null ? "missing" : first.location()) : ""));
                return;
            }
            String id = first.location().substring(first.location().lastIndexOf('/') + 1);
            if (first.body().isEmpty()) {
                R.fail(task, "The status and the Location are right, but the answer has no body. The order itself belongs there too.", "{\"customerEmail\":\"asha@shop.in\",\"totalPaise\":7000,\"id\":" + id + "}", first.text());
                return;
            }
            if (!Integer.valueOf(7000).equals(first.fields().get("totalPaise"))) {
                R.fail(task, "The total should be 2 kulfis (2 x 2000) plus 1 custard (3000).", "\"totalPaise\":7000", first.text());
                return;
            }
            if (!"asha@shop.in".equals(first.fields().get("customerEmail")) || !id.equals(String.valueOf(first.fields().get("id")))) {
                R.fail(task, "The body should be the saved order: its id (the one in Location), customerEmail and totalPaise.", "{\"customerEmail\":\"asha@shop.in\",\"totalPaise\":7000,\"id\":" + id + "}", first.text());
                return;
            }
            Answer read = answer(get("/orders/" + id));
            if (orders() != before + 1 || !first.fields().equals(read.fields())) {
                R.fail(task, "The order should be saved once, so that GET /orders/" + id + " shows it.", first.body(), read.text() + (orders() == before + 1 ? "" : ", and " + (orders() - before) + " new orders in the database"));
                return;
            }
            if (left("KUL-1") == 10 && left("CUS-1") == 5) {
                boolean taken = checkout("asha@shop.in", new Line("KUL-1", 11)).status() != 201; // take(...) refuses that, with or without a transaction
                R.fail(task, taken ? "The order is saved, but the stock did not go down. JPA writes the change of a loaded item only inside a transaction that may write: does checkout run in one (chapter 23)?"
                        : "The order is saved, but the stock did not go down, and even 11 kulfis were sold when there were 10. Nobody takes the items from the shelf: StockItem has a method for that.", "KUL-1: 8, CUS-1: 4", "KUL-1: 10, CUS-1: 5");
                return;
            }
            if (left("KUL-1") != 8 || left("CUS-1") != 4) {
                R.fail(task, "The stock should go down by what was bought: 2 of 10 kulfis and 1 of 5 custards.", "KUL-1: 8, CUS-1: 4", "KUL-1: " + left("KUL-1") + ", CUS-1: " + left("CUS-1"));
                return;
            }
            shelf("KAC-1", "Kachori", 2200, 4);
            Answer second = checkout("ravi@shop.in", new Line("CUS-1", 3), new Line("SAM-1", 1), new Line("KAC-1", 2));
            if (second.status() != 201 || !Integer.valueOf(15200).equals(second.fields().get("totalPaise")) || !"ravi@shop.in".equals(second.fields().get("customerEmail"))) {
                R.fail(task, "The first order is right. Then ravi@shop.in bought 3 custards (3 x 3000), the last samosa (1800), and 2 kachoris (2 x 2200), which we had put on the shelf for this check. Every price comes from the item in the database.", "201 with \"customerEmail\":\"ravi@shop.in\" and \"totalPaise\":15200", second.text());
                return;
            }
            Answer minus = checkout("asha@shop.in", new Line("KUL-1", -3));
            if (minus.status() != 400) {
                R.fail(task, "An order for -3 kulfis must be refused. The rule stands in CheckoutRequest already (@Positive), but Spring looks at the rules only when the controller asks for it (chapter 16).", "400", minus.text());
                return;
            }
            R.pass(task, "A real checkout: validated input, stock and order changed in one transaction, and a 201 that points to the new order.");
        });
    }

    /** What is wrong with the status or the title of an error answer; or null. */
    private static String wrongProblem(Answer a, int code, String title, String exception) {
        boolean untouched = a.thrown() != null && a.thrown().getClass().getSimpleName().equals(exception) || a.fields().get("title") == null && a.body().isEmpty();
        if (untouched) {
            return (exception.startsWith("Out") ? "The service threw an " : "Spring threw a ") + exception + ", and no handler of yours took it. ApiErrors needs a method with @ExceptionHandler for it.";
        }
        if (a.status() != code) {
            return "The status should be " + code + ", not " + a.status() + ".";
        }
        return title.equals(a.fields().get("title")) ? null : "The title should read exactly: " + title + ".";
    }

    @Test
    void checkoutErrors() {
        R.task("checkout_errors", () -> {
            String task = "checkout_errors";
            fillShelf();
            int before = orders();
            Answer bad = checkout("not-an-email");
            if (bad.status() == 404 || bad.status() == 405 || bad.thrown() instanceof UnsupportedOperationException) {
                R.fail(task, "There is no checkout yet that could fail. Do the first task before this one.");
                return;
            }
            String wrong = wrongProblem(bad, 400, "Invalid request", "MethodArgumentNotValidException");
            if (wrong == null) {
                wrong = !(bad.fields().get("errors") instanceof Map<?, ?> e) ? "The problem needs a property called errors: a map with each field and its message."
                        : !e.containsKey("customerEmail") || !e.containsKey("items") ? "Two fields are wrong here, the email and the items. Both belong into errors." : null;
            }
            if (wrong != null) {
                R.fail(task, "We sent a bad email and no items. " + wrong, "400 {\"title\":\"Invalid request\",\"errors\":{...}}", bad.text());
                return;
            }
            Answer zero = checkout("asha@shop.in", new Line("KUL-1", 0));
            // The message as the rule has it: the learner may have given the rule words of its own.
            String rule = validator.validate(new CheckoutRequest("asha@shop.in", List.of(new CheckoutRequest.Line("KUL-1", 0)))).stream().map(v -> v.getMessage()).findFirst().orElse("must be greater than 0");
            if (!Map.of("items[0].quantity", rule).equals(zero.fields().get("errors"))) {
                R.fail(task, "We ordered 0 kulfis with a good email. Then errors should hold this one field, with the message of its rule: getField() and getDefaultMessage().", "\"errors\":{\"items[0].quantity\":\"" + rule + "\"}", zero.text());
                return;
            }
            Answer spaces = checkout("   ", new Line("KUL-1", 1));
            if (spaces.status() != 400 || !(spaces.fields().get("errors") instanceof Map<?, ?> two) || !two.containsKey("customerEmail")) {
                R.fail(task, "An email of three spaces breaks two rules at once, @NotBlank and @Email, so there are two messages for one field. Your handler did not get over that: a map keeps one value for each key, and Collectors.toMap stops at the second one unless you say what to do with it.", "400 with one message for customerEmail", spaces.text());
                return;
            }
            Answer samosas = checkout("ravi@shop.in", new Line("KUL-1", 1), new Line("SAM-1", 5));
            wrong = wrongProblem(samosas, 409, "Out of stock", "OutOfStockException");
            if (wrong == null && !"SAM-1".equals(samosas.fields().get("sku"))) {
                wrong = "The problem needs a property called sku, with the sku that has run out.";
            }
            if (wrong != null) {
                R.fail(task, "We ordered 5 samosas, and there was 1. " + wrong, "409 {\"title\":\"Out of stock\",\"sku\":\"SAM-1\"}", samosas.text());
                return;
            }
            String detail = new OutOfStockException("SAM-1").getMessage();
            if (!detail.equals(samosas.fields().get("detail"))) {
                R.fail(task, "The 409 should also say which item, in its detail: take the message of the exception.", "\"detail\":\"" + detail + "\"", samosas.text());
                return;
            }
            if (!bad.problem(400, "Invalid request") || !samosas.problem(409, "Out of stock")) {
                R.fail(task, "The fields are right, but the answer is ordinary JSON. Return a ProblemDetail from the handler: then the answer gets the content type for errors.", "application/problem+json", bad.type() + " and " + samosas.type());
                return;
            }
            if (left("KUL-1") != 10) {
                R.fail(task, "The samosas ran out, but the kulfi was still taken: the checkout must be one transaction.", "KUL-1: 10", "KUL-1: " + left("KUL-1"));
                return;
            }
            Answer unknown = checkout("ravi@shop.in", new Line("NOPE", 1));
            if (unknown.status() != 409 || !"NOPE".equals(unknown.fields().get("sku"))) {
                R.fail(task, "A sku that the shop does not have is out of stock too: 409, with that sku.", "409 {\"title\":\"Out of stock\",\"sku\":\"NOPE\"}", unknown.text());
                return;
            }
            // A valid address of 266 letters: the column holds 255, so the database refuses the order at the very end.
            Answer unsaved = checkout("a".repeat(60) + "@" + ("b".repeat(50) + ".").repeat(4) + "in", new Line("KUL-1", 1));
            if (unsaved.status() >= 500 && left("KUL-1") != 10) {
                R.fail(task, "The database refused to save an order (its email was too long), but the kulfi was still taken from stock. The whole checkout must be one transaction.", "KUL-1: 10", "KUL-1: " + left("KUL-1"));
                return;
            }
            if (unsaved.status() != 201 && orders() != before) {
                R.fail(task, "Every one of those checkouts failed, but an order was saved. A failed checkout must leave nothing behind.", "0 new orders", (orders() - before) + " new orders");
                return;
            }
            R.pass(task, "Every failure is a clear ProblemDetail, and a failed checkout changes nothing. You have built a real Spring Boot API.");
        });
    }
}
