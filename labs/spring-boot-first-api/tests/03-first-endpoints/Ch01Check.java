package com.shop.check;

import java.lang.reflect.Field;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch01Check {
    @Autowired
    MockMvc mvc;

    /** The learner's constant MERCHANTS, with the merchant that prepare.sh has added for this run. */
    static List<String> merchantsInTheClass() throws Exception {
        Field f = Class.forName(Ch01Check.class.getPackageName().replaceFirst("\\.check$", "") + ".MerchantController").getDeclaredField("MERCHANTS");
        f.setAccessible(true);
        return ((List<?>) f.get(null)).stream().map(String::valueOf).toList();
    }

    static String json(List<String> names) {
        return names.stream().map(n -> "\"" + n + "\"").collect(Collectors.joining(",", "[", "]"));
    }

    @Test
    void hello() {
        R.task("hello", () -> {
            MvcResult r = mvc.perform(get("/hello")).andReturn();
            int code = r.getResponse().getStatus();
            String body = r.getResponse().getContentAsString();
            if (code == 404) {
                R.fail("hello", "GET /hello returned 404: there is no method mapped to /hello yet.", "200", "404");
            } else if (code == 405) {
                R.fail("hello", "GET /hello returned 405: a method is mapped to /hello, but not for GET. Look at the annotation above it.", "200", "405");
            } else if (code == 200 && (body.equals("Hello from the Shop API!") || body.equals("Hello from PaySetu!"))) {
                R.pass("hello", "Your first endpoint: @GetMapping told Spring to call your method for GET /hello, and Spring sent its String back as the response.");
            } else if (code == 200 && body.isEmpty()) {
                R.fail("hello", "GET /hello answers with nothing. What the client gets is what the method gives back with return. (System.out.println writes into the log of the app, and no client sees that.)", "200 Hello from the Shop API!", "200 and an empty body");
            } else if (code == 200 && body.strip().equals("Hello from the Shop API!")) {
                R.fail("hello", "The words are right, but there is a space or a new line too many in front of the text or behind it.", "\"Hello from the Shop API!\"", "\"" + body + "\"");
            } else {
                R.fail("hello", "GET /hello answered, but with different text. Mind the capital letters and the !.", "200 Hello from the Shop API!", code + " " + body);
            }
        });
    }

    @Test
    void merchants() {
        R.task("merchants", () -> {
            MvcResult r = mvc.perform(get("/merchants")).andReturn();
            int code = r.getResponse().getStatus();
            String body = r.getResponse().getContentAsString();
            List<String> names = merchantsInTheClass();
            String want = json(names.stream().sorted().toList());
            String added = names.contains("Book Bazaar") ? " (For this check we put a fourth merchant into MERCHANTS: Book Bazaar.)" : "";
            boolean all = names.stream().allMatch(body::contains);
            String type = String.valueOf(r.getResponse().getContentType());
            if (code == 404) {
                R.fail("merchants", "GET /merchants returned 404: there is no method mapped to /merchants yet.", "200", "404");
            } else if (code == 405) {
                R.fail("merchants", "GET /merchants returned 405: a method is mapped to /merchants, but not for GET. Look at the annotation above it.", "200", "405");
            } else if (code == 200 && body.equals(want) && !names.get(0).equals("Kirana King")) {
                R.fail("merchants", "The answer is right, but only because the order inside MERCHANTS is another one now. The constant should stay as it was, with Kirana King first; the method sorts a copy of it.");
            } else if (code == 200 && body.equals(want)) {
                R.pass("merchants", "You returned a List and Spring turned it into a JSON array for you, sorted A to Z.");
            } else if (code == 200 && body.contains("Kirana") && !all) {
                R.fail("merchants", "We put a fourth merchant into MERCHANTS for this check, Book Bazaar, and your answer does not know it: the names are written into the method by hand. Build the sorted copy from MERCHANTS.", want, body);
            } else if (code == 200 && all && type.startsWith("text/plain")) {
                R.fail("merchants", "The names are there, but your method gives back one text, not a list. Return the List itself: Spring makes the JSON out of it, with the quotes and the brackets." + added, want, body);
            } else if (code == 200 && all) {
                R.fail("merchants", "The names are there, but not in A to Z order. Sort a copy of the list before returning it." + added, want, body);
            } else {
                R.fail("merchants", "GET /merchants should return the names A to Z as a JSON array.", want, code + " " + body);
            }
        });
    }
}
