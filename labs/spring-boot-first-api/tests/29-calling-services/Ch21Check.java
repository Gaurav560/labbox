package com.shop.check;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.Executors;

import com.sun.net.httpserver.HttpServer;
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch21Check {
    /**
     * A fake supplier. KUL-1 has 120, SAM-1 has 35, MISSING is not stocked (404), BUSY answers 429, BROKEN answers 500,
     * TIRED answers after 0.6 seconds, SLOW after 3 seconds.
     */
    static final HttpServer SUPPLIER;
    static final Queue<String> ASKED = new ConcurrentLinkedQueue<>();

    static {
        try {
            SUPPLIER = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
        SUPPLIER.createContext("/", ex -> {
            String path = ex.getRequestURI().getPath();
            ASKED.add(ex.getRequestMethod() + " " + path);
            String sku = path.startsWith("/stock/") ? path.substring("/stock/".length()) : "";
            int code = switch (sku) {
                case "", "MISSING" -> 404;
                case "BUSY" -> 429;
                case "BROKEN" -> 500;
                default -> 200;
            };
            String body = code == 200 ? "{\"sku\": \"" + sku + "\", \"available\": " + (sku.equals("SAM-1") ? 35 : 120) + "}" : "{\"error\": \"no\"}";
            try {
                Thread.sleep(sku.equals("SLOW") ? 3000 : sku.equals("TIRED") ? 600 : 0);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
            byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
            ex.getResponseHeaders().add("Content-Type", "application/json");
            ex.sendResponseHeaders(code, bytes.length);
            ex.getResponseBody().write(bytes);
            ex.close();
        });
        SUPPLIER.setExecutor(Executors.newCachedThreadPool());
        SUPPLIER.start();
    }

    @DynamicPropertySource
    static void supplierUrl(DynamicPropertyRegistry registry) {
        registry.add("supplier.base-url", () -> "http://127.0.0.1:" + SUPPLIER.getAddress().getPort());
    }

    @AfterAll
    static void stop() {
        SUPPLIER.stop(0);
    }

    @Autowired
    MockMvc mvc;
    @Autowired
    JsonMapper json;

    /** What the shop answers. An exception that nobody catches is what a customer sees as 500. */
    private record Answer(int status, String body, long took, Throwable thrown) {
        String text() {
            return status + (thrown == null ? " " + body : " (" + thrown.getClass().getSimpleName() + ": " + String.valueOf(thrown.getMessage()).lines().findFirst().orElse("") + ")");
        }
    }

    private Answer ask(String sku) throws Exception {
        long start = System.currentTimeMillis();
        try {
            var response = mvc.perform(get("/supplier-stock/" + sku)).andReturn().getResponse();
            return new Answer(response.getStatus(), response.getContentAsString(), System.currentTimeMillis() - start, null);
        } catch (ServletException e) {
            return new Answer(500, "", System.currentTimeMillis() - start, e.getCause() == null ? e : e.getCause());
        }
    }

    /** The number under "available", or null when there is none. */
    private Integer available(Answer answer) {
        if (answer.status() != 200) {
            return null;
        }
        JsonNode number = json.readTree(answer.body()).path("available");
        return number.isInt() ? number.intValue() : null;
    }

    @Test
    void fetchStock() {
        R.task("fetch_stock", () -> {
            ASKED.clear();
            Answer kulfi = ask("KUL-1");
            if (ASKED.isEmpty()) {
                R.fail("fetch_stock", "The shop answered without asking the supplier. The request goes out at the last step, body(...); retrieve() alone sends nothing.", "GET /stock/KUL-1 arrives at the supplier", "nothing arrived, and the shop answered " + kulfi.text());
                return;
            }
            if (!ASKED.contains("GET /stock/KUL-1")) {
                R.fail("fetch_stock", "The supplier was asked for something else.", "GET /stock/KUL-1", String.join(", ", ASKED));
                return;
            }
            Answer samosa = ask("SAM-1");
            boolean right = Integer.valueOf(120).equals(available(kulfi)) && Integer.valueOf(35).equals(available(samosa));
            if (right) {
                R.pass("fetch_stock", "RestClient called the supplier, and Jackson read its JSON into a SupplierStock record.");
            } else {
                R.fail("fetch_stock", "GET /supplier-stock/... should show the number that the supplier reports: here 120 for KUL-1 and 35 for SAM-1.", "120 and 35 under available", kulfi.text() + " and " + samosa.text());
            }
        });
    }

    @Test
    void handleSupplierErrors() {
        R.task("handle_supplier_errors", () -> {
            String task = "handle_supplier_errors";
            ASKED.clear();
            Answer missing = ask("MISSING");
            if (ASKED.isEmpty()) {
                R.fail(task, "The shop does not ask the supplier yet. Do the first task before this one.");
                return;
            }
            if (!Integer.valueOf(0).equals(available(missing))) {
                R.fail(task, "When the supplier answers 404, the item is simply not stocked: answer 200 with available 0.", "200 with \"available\": 0", missing.text());
                return;
            }
            Answer slow = ask("SLOW");
            if (slow.took() > 1900) {
                slow = ask("SLOW"); // a second try, in case this machine was busy
            }
            if (slow.took() > 1900) {
                R.fail(task, "A slow supplier held the request for " + slow.took() + " ms. Give the client a read timeout of 1 second, and give the request factory to the builder.", "about 1000 ms", slow.took() + " ms");
                return;
            }
            if (slow.status() != 503) {
                R.fail(task, "When the supplier is too slow, answer 503 Service Unavailable.", "503", slow.text());
                return;
            }
            Answer tired = ask("TIRED");
            if (!Integer.valueOf(120).equals(available(tired))) {
                R.fail(task, "A supplier that needs 0.6 seconds is not too slow, but the shop gave up on it. Wait up to 1 second: Duration.ofSeconds(1), or 1000 when you give a number, which counts milliseconds.", "200 with \"available\": 120", tired.text());
                return;
            }
            for (String sku : new String[] {"BROKEN", "BUSY"}) {
                Answer answer = ask(sku);
                String what = sku.equals("BROKEN") ? "500 (the supplier is broken)" : "429 (the supplier has too many requests)";
                if (available(answer) != null) {
                    R.fail(task, "The supplier answered " + what + ", and the shop says available " + available(answer) + ". Only a 404 means 0. Every other failure must reach the controller.", "503", answer.text());
                    return;
                }
                if (answer.status() != 503) {
                    R.fail(task, "The supplier answered " + what + ". That is a RestClientException too: answer 503.", "503", answer.text());
                    return;
                }
            }
            R.pass(task, "A 404 means \"not stocked\", and a broken or slow supplier fails fast with 503 instead of hanging the shop.");
        });
    }
}
