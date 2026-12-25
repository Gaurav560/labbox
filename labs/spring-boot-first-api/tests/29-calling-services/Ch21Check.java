package com.shop.check;

import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.Executors;

import com.shop.supplier.SupplierClient;
import com.sun.net.httpserver.HttpServer;
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.MapPropertySource;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.client.ResourceAccessException;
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
    @Autowired
    ConfigurableApplicationContext ctx;

    /** What the shop answers. An exception that nobody catches is what a customer sees as 500. */
    private record Answer(int status, String body, long took, Throwable thrown) {
        String text() {
            return status + (thrown == null ? " " + body : " (" + thrown.getClass().getSimpleName() + ": " + String.valueOf(thrown.getMessage()).lines().findFirst().orElse("") + ")");
        }
    }

    private Answer ask(String sku) throws Exception {
        long start = System.currentTimeMillis();
        try {
            var response = mvc.perform(get("/supplier-stock/{sku}", sku)).andReturn().getResponse();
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

    /** Nothing arrived at the supplier: where did the request stop? */
    private static String noQuestion(Answer kulfi) {
        String why = kulfi.thrown() == null ? "" : String.valueOf(kulfi.thrown().getMessage());
        if (why.startsWith("Not enough variable values")) {
            return "The request was never sent, because the placeholder in the path got no value. Behind the path, uri(...) takes the value for each placeholder.";
        }
        if (kulfi.thrown() instanceof ResourceAccessException) {
            return "Your code asked at another address than the supplier's. The builder has the address already, from the setting supplier.base-url, and in this check the supplier lives somewhere else than on your machine. Give uri(...) only the path.";
        }
        if (kulfi.thrown() != null) {
            return "The request was never sent: your code stopped before that. " + R.stopped(kulfi.thrown()) + ".";
        }
        return "The shop answered without asking the supplier. The request goes out at the last step, body(...); retrieve() alone sends nothing.";
    }

    @Test
    void fetchStock() {
        R.task("fetch_stock", () -> {
            ASKED.clear();
            Answer kulfi = ask("KUL-1");
            if (ASKED.isEmpty()) {
                R.fail("fetch_stock", noQuestion(kulfi), "GET /stock/KUL-1 arrives at the supplier", "nothing arrived, and the shop answered " + kulfi.text());
                return;
            }
            if (!ASKED.contains("GET /stock/KUL-1")) {
                R.fail("fetch_stock", "The supplier was asked for something else.", "GET /stock/KUL-1", String.join(", ", ASKED));
                return;
            }
            Answer samosa = ask("SAM-1");
            boolean right = Integer.valueOf(120).equals(available(kulfi)) && Integer.valueOf(35).equals(available(samosa));
            List<String> fields = SupplierClient.SupplierStock.class.isRecord() ? Arrays.stream(SupplierClient.SupplierStock.class.getRecordComponents()).map(c -> c.getName()).toList() : List.of("available");
            if (right) {
                ASKED.clear();
                ask("A?B");
                R.pass("fetch_stock", "RestClient called the supplier, and Jackson read its JSON into a SupplierStock record." + (ASKED.contains("GET /stock/A?B") ? ""
                        : " One remark: we also asked for a sku with an odd character, A?B, and the supplier was asked for " + (ASKED.isEmpty() ? "nothing" : String.join(", ", ASKED)) + ". The form with the placeholder {sku} encodes such characters."));
            } else if (!fields.contains("available")) {
                R.fail("fetch_stock", "Jackson looks for each field of the record in the JSON by its name. The JSON has sku and available, and your SupplierStock has " + String.join(" and ", fields) + ".", "SupplierStock with sku and available", kulfi.text());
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
            Answer tired = ask("TIRED");
            if (!Integer.valueOf(120).equals(available(tired))) {
                R.fail(task, tired.status() == 503 || tired.thrown() instanceof ResourceAccessException
                        ? "A supplier that needs 0.6 seconds is not too slow, but the shop gave up on it. Wait up to 1 second: Duration.ofSeconds(1), or 1000 when you give a number, which counts milliseconds."
                        : "First the shop must show the number of a supplier that is well: do the first task before this one.", "200 with \"available\": 120", tired.text());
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
                R.fail(task, available(slow) != null ? "The supplier was too slow, and the shop says available " + available(slow) + ". Only a 404 means 0. Every other failure must reach the controller."
                        : "When the supplier is too slow, answer 503 Service Unavailable." + (slow.thrown() == null ? "" : " The call ended with an exception that the controller does not catch: " + slow.thrown().getClass().getSimpleName() + "."), "503", slow.text());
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
            // The limits belong to the client itself: the job of the next step calls it too, without the controller.
            SupplierClient client = ctx.getBean(SupplierClient.class);
            long waited = timed(() -> client.available("SLOW"));
            if (waited > 1900) {
                waited = timed(() -> client.available("SLOW")); // a second try, in case this machine was busy
            }
            if (waited > 1900) {
                R.fail(task, "The controller gives up after a second, but the client itself waited " + waited + " ms for the slow supplier, and that thread was busy all the time. Set the limit in the constructor of SupplierClient.", "about 1000 ms", waited + " ms");
                return;
            }
            waited = timedConnect();
            if (waited > 1900) {
                waited = timedConnect();
            }
            if (waited > 1900) {
                R.fail(task, "We gave your client the address of a supplier that never opens a connection, and it was still waiting after " + waited + " ms. The read timeout begins only when the connection is there. The connection needs a limit of its own, 1 second too.", "about 1000 ms", "more than " + waited + " ms");
                return;
            }
            R.pass(task, "A 404 means \"not stocked\", and a broken or slow supplier fails fast with 503 instead of hanging the shop.");
        });
    }

    /** Runs a call in a thread of its own and says how long it took; after 2.5 seconds nobody waits any longer. */
    private static long timed(Runnable call) throws InterruptedException {
        Thread t = new Thread(() -> {
            try {
                call.run();
            } catch (RuntimeException expected) {
                // a failure is fine here: only the time counts
            }
        });
        t.setDaemon(true);
        long start = System.currentTimeMillis();
        t.start();
        t.join(2500);
        return System.currentTimeMillis() - start;
    }

    /** How long a new client of the learner's class waits for a computer that never opens the connection. */
    private long timedConnect() throws Exception {
        List<Socket> line = new ArrayList<>();
        try (ServerSocket deaf = new ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))) {
            boolean full = false;
            for (int i = 0; i < 20 && !full; i++) { // nobody accepts: soon the line is full, and nobody else gets a connection
                Socket s = new Socket();
                line.add(s);
                try {
                    s.connect(deaf.getLocalSocketAddress(), 200);
                } catch (IOException e) {
                    full = true;
                }
            }
            if (!full) {
                return 0;
            }
            var other = new MapPropertySource("check", Map.of("supplier.base-url", "http://127.0.0.1:" + deaf.getLocalPort()));
            ctx.getEnvironment().getPropertySources().addFirst(other);
            SupplierClient client;
            try {
                client = ctx.getAutowireCapableBeanFactory().createBean(SupplierClient.class);
            } finally {
                ctx.getEnvironment().getPropertySources().remove("check");
            }
            return timed(() -> client.available("KUL-1"));
        } finally {
            for (Socket s : line) {
                s.close();
            }
        }
    }
}
