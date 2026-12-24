import module java.base;
import module java.net.http;
import module jdk.httpserver;

/**
 * A small platform for Opsdesk. It does what a real one does (Kubernetes, or the container service of a cloud):
 *   1. it runs two copies of the jar, on ports of their own, and starts a copy again when it has ended;
 *   2. every second it asks each copy whether it is ready, and gives requests only to those that say yes;
 *   3. its door is https://opsdesk.kaveri.cloud. HTTPS ends here: a copy gets plain HTTP, and the header X-Forwarded-Proto;
 *   4. the copies take turns.
 * platform.sh starts it. What stands behind platform.sh goes on to both copies, except own-keys: then each copy gets a key of its own.
 */
public class Platform {

    static class Copy {
        final int port;
        volatile boolean ready;
        volatile long waitingSince; // 0 as soon as it was ready once

        Copy(int port) {
            this.port = port;
        }
    }

    final List<Copy> copies = List.of(new Copy(8081), new Copy(8082));
    final Path folder = Path.of("/tmp/opsdesk-platform");
    final AtomicInteger turn = new AtomicInteger();
    final HttpClient inside = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(1)).build();
    boolean open;

    public static void main(String[] args) throws Exception {
        System.setProperty("jdk.httpclient.allowRestrictedHeaders", "host"); // the copies must see the name that the client called
        System.setProperty("sun.net.httpserver.nodelay", "true");
        new Platform().open(new ArrayList<>(List.of(args)));
    }

    void open(List<String> settings) throws Exception {
        boolean ownKeys = settings.remove("own-keys");
        HttpsServer door;
        try {
            door = HttpsServer.create(new InetSocketAddress(443), 0); // 443 is the port of HTTPS: nobody has to write it
        } catch (BindException e) {
            say("Port 443 was already in use. Does a platform still run in another terminal? End it there with Ctrl+C.");
            return;
        }
        door.setHttpsConfigurator(new HttpsConfigurator(certificate()));
        door.setExecutor(Executors.newVirtualThreadPerTaskExecutor());
        door.createContext("/", this::pass);
        door.start();
        var clock = Executors.newScheduledThreadPool(1);
        for (Copy copy : copies) {
            Thread.startVirtualThread(() -> run(copy, settings, ownKeys));
            clock.scheduleWithFixedDelay(() -> mark(copy, isReady(copy)), 1, 1, TimeUnit.SECONDS);
        }
    }

    /** Starts one copy, and again whenever it has ended. */
    void run(Copy copy, List<String> settings, boolean ownKeys) {
        var command = new ArrayList<>(List.of("java", "-jar", "target/opsdesk-1.1.0.jar", "--spring.profiles.active=platform", "--server.port=" + copy.port));
        command.addAll(settings);
        var start = new ProcessBuilder(command).redirectErrorStream(true).redirectOutput(log(copy).toFile());
        if (ownKeys) {
            start.environment().put("OPSDESK_STATE_SECRET", UUID.randomUUID().toString());
        }
        try {
            while (true) {
                Process process = start.start();
                copy.waitingSince = System.nanoTime();
                Runtime.getRuntime().addShutdownHook(new Thread(process::destroy));
                Files.writeString(folder.resolve("copy-" + copy.port + ".pid"), process.pid() + "\n");
                say("copy " + copy.port + " starts");
                int code = process.waitFor();
                say("copy " + copy.port + " has ended, exit code " + code + (copy.waitingSince == 0 ? "" : ", and was never ready. Its log: " + log(copy)));
                Thread.sleep(1000);
            }
        } catch (IOException | InterruptedException e) {
            say("copy " + copy.port + " cannot start: " + e.getMessage());
        }
    }

    /** The question that a platform asks again and again. No answer means no. */
    boolean isReady(Copy copy) {
        var question = HttpRequest.newBuilder(URI.create("http://localhost:" + copy.port + "/actuator/health/readiness")).timeout(Duration.ofSeconds(2)).build();
        try {
            return inside.send(question, HttpResponse.BodyHandlers.discarding()).statusCode() == 200;
        } catch (IOException | InterruptedException e) {
            return false;
        }
    }

    synchronized void mark(Copy copy, boolean ready) {
        if (copy.ready != ready) {
            copy.ready = ready;
            say("copy " + copy.port + (ready ? " is ready: it gets requests" : " does not answer: it gets no more requests"));
        }
        if (ready) {
            copy.waitingSince = 0;
        } else if (copy.waitingSince != 0 && System.nanoTime() - copy.waitingSince > 60_000_000_000L) {
            say("copy " + copy.port + " is not ready after a minute. Its log: " + log(copy));
            copy.waitingSince = System.nanoTime();
        }
        if (!open && copies.stream().allMatch(c -> c.ready)) {
            open = true;
            say("Opsdesk is running at https://opsdesk.kaveri.cloud/mcp, in two copies. Ctrl+C ends everything.");
        }
    }

    /** One request from outside: to a copy that is ready, and the answer back. */
    void pass(HttpExchange outside) throws IOException {
        try (outside) {
            byte[] body = outside.getRequestBody().readAllBytes();
            for (Copy copy = next(); copy != null; copy = next()) {
                HttpResponse<InputStream> answer;
                try {
                    answer = inside.send(request(outside, copy, body), HttpResponse.BodyHandlers.ofInputStream());
                } catch (ConnectException e) {
                    mark(copy, false); // this copy never got the request, so another one may have it
                    continue;
                } catch (IOException e) {
                    // It got the request, and nobody knows what it did with it. Sent again, the work could be done twice.
                    refuse(outside, 502, "copy " + copy.port + " broke off");
                    return;
                }
                answer(outside, answer);
                return;
            }
            refuse(outside, 503, "no copy is ready");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    Copy next() {
        List<Copy> ready = copies.stream().filter(copy -> copy.ready).toList();
        return ready.isEmpty() ? null : ready.get(Math.floorMod(turn.getAndIncrement(), ready.size()));
    }

    /** The same request for a copy. X-Forwarded headers from outside stay outside: there, anybody can write what they like. */
    HttpRequest request(HttpExchange outside, Copy copy, byte[] body) {
        var request = HttpRequest.newBuilder(URI.create("http://localhost:" + copy.port + outside.getRequestURI()))
                .method(outside.getRequestMethod(), HttpRequest.BodyPublishers.ofByteArray(body));
        outside.getRequestHeaders().forEach((name, values) -> {
            String n = name.toLowerCase(Locale.ROOT);
            if (!n.startsWith("x-forwarded") && !Set.of("forwarded", "connection", "content-length", "transfer-encoding", "upgrade", "expect").contains(n)) {
                values.forEach(value -> request.header(name, value));
            }
        });
        return request.header("X-Forwarded-Proto", "https").build();
    }

    void answer(HttpExchange outside, HttpResponse<InputStream> answer) throws IOException {
        answer.headers().map().forEach((name, values) -> {
            if (!Set.of("connection", "content-length", "transfer-encoding", "keep-alive").contains(name.toLowerCase(Locale.ROOT))) {
                outside.getResponseHeaders().put(name, values);
            }
        });
        long length = answer.headers().firstValueAsLong("content-length").orElse(0);
        boolean empty = answer.statusCode() == 202 || answer.statusCode() == 204;
        outside.sendResponseHeaders(answer.statusCode(), empty ? -1 : length);
        try (InputStream in = answer.body(); OutputStream out = outside.getResponseBody()) {
            byte[] part = new byte[8192];
            for (int n = in.read(part); n >= 0; n = in.read(part)) {
                out.write(part, 0, n);
                out.flush(); // a stream must arrive line by line, and not at its end
            }
        }
    }

    void refuse(HttpExchange outside, int status, String why) throws IOException {
        say(status + " for a request: " + why);
        byte[] text = ("{\"error\":\"" + why + "\"}\n").getBytes(StandardCharsets.UTF_8);
        outside.getResponseHeaders().set("Content-Type", "application/json");
        outside.sendResponseHeaders(status, text.length);
        outside.getResponseBody().write(text);
    }

    SSLContext certificate() throws Exception {
        char[] password = "only-for-the-lab".toCharArray();
        KeyStore store = KeyStore.getInstance(folder.resolve("door.p12").toFile(), password);
        var keys = KeyManagerFactory.getInstance("PKIX");
        keys.init(store, password);
        var context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), null, null);
        return context;
    }

    Path log(Copy copy) {
        return folder.resolve("copy-" + copy.port + ".log");
    }

    static void say(String text) {
        System.out.println(LocalTime.now().format(DateTimeFormatter.ofPattern("HH:mm:ss")) + "  " + text);
    }
}
