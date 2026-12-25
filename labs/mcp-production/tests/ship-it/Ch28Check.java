package com.opsdesk.check;

import java.io.StringReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 11: a registry entry that a host can start from, whose versions agree, and a rename that breaks nobody. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch28Check {

    /** Ways to say that a name is the old one. */
    static final Pattern OLD = Pattern.compile("(?i)\\b(deprecated|obsolete|outdated|legacy|retired|superseded|replaced|renamed|no longer|any ?more|is old"
            + "|(be|is|gets) removed|(old|older|former|previous) (name|tool)|new name|now called|go(es)? away)\\b");

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();

    static final String NAME = "cloud.kaveri/opsdesk";
    static final String IMAGE = "ghcr.io/kaveri-cloud/opsdesk";
    static final String SECRET = "OPSDESK_STATE_SECRET";
    /** How the value of that variable begins in the learner's machine. */
    static final String KEY = "lab-only-request-state-key";
    static final String ABOUT = "Service, severity, status, title and team of one open or resolved incident, by its id (like INC-2041).";
    static final String REMOTE = "https://opsdesk.kaveri.cloud/mcp";
    static final String LABEL = "io.modelcontextprotocol.server.name";

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry r) {
        r.add("server.port", () -> PORT);
        r.add("opsdesk.allowed-hosts", () -> "127.0.0.1:" + PORT + ",localhost:" + PORT);
        r.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", AUTH::issuer);
        r.add("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", AUTH::jwks);
    }

    @AfterAll
    static void stop() {
        AUTH.stop();
    }

    Modern client() {
        var m = new Modern(PORT);
        m.extraHeaders.put("Authorization", "Bearer " + AUTH.token("http://localhost:8080/mcp", List.of("incidents:read"), "check", 300));
        return m;
    }

    /** What is wrong, in one sentence, with what was expected and what is there. */
    record Miss(String message, String expected, String actual) {
    }

    @Test
    void serverJson() {
        R.task("server_json", () -> {
            Path file = Path.of("server.json");
            if (!Files.exists(file)) {
                R.fail("server_json", "there is no server.json in 11-ship-it any more. It belongs next to the pom.");
                return;
            }
            JsonNode s;
            try {
                s = JsonMapper.builder().build().readTree(Files.readString(file));
            } catch (JacksonException e) {
                int line = e.getLocation() == null ? 0 : e.getLocation().getLineNr();
                R.fail("server_json", "server.json is not valid JSON" + (line > 0 ? ". Reading stopped in line " + line : "") + ": " + e.getOriginalMessage()
                        + ". The usual reason is one comma, quote or bracket too many or too few, often in the line before.");
                return;
            }
            Miss miss = null;
            for (Problem p : List.<Problem>of(() -> head(s), () -> pack(s), () -> env(s), () -> remote(s), () -> label(s), () -> versions(s))) {
                if (miss == null) miss = p.find();
            }
            if (miss != null) {
                R.fail("server_json", miss.message(), miss.expected(), miss.actual());
                return;
            }
            R.pass("server_json", NAME + " " + s.path("version").asString() + ": a host can start the image, knows which secret to ask for, or can reach the "
                    + "running Opsdesk. The image carries its owner's label, and all four versions agree.");
        });
    }

    interface Problem {
        Miss find() throws Exception;
    }

    static String text(JsonNode n) {
        return n.isString() ? n.stringValue().strip() : "";
    }

    static String show(JsonNode n) {
        return n.isMissingNode() ? "(nothing)" : n.toString();
    }

    /** $schema, name, description. */
    static Miss head(JsonNode s) {
        if (!text(s.path("$schema")).matches("https://static\\.modelcontextprotocol\\.io/schemas/\\d{4}-\\d{2}-\\d{2}/server\\.schema\\.json")) {
            return new Miss("server.json does not say which format it follows. That is $schema, with the same address as in the tide tables' entry.",
                    "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json", show(s.path("$schema")));
        }
        String name = text(s.path("name"));
        if (!name.equals(NAME)) {
            String why = name.startsWith("kaveri.cloud") ? "the domain in name stands the usual way round. A registry wants it backwards, the last part first, as in com.example."
                    : !name.contains("/") ? "a name in a registry has two parts with a slash between them: the owner's domain backwards, then the server."
                    : name.startsWith("cloud.kaveri/") ? "the part after the slash is the server's own name: opsdesk, in small letters."
                    : "Kaveri Cloud owns the domain kaveri.cloud, so name begins with that domain, backwards. Then come a slash and opsdesk.";
            return new Miss(why, "Kaveri Cloud's domain backwards, a slash, opsdesk", name.isEmpty() ? show(s.path("name")) : name);
        }
        String d = text(s.path("description"));
        if (d.isEmpty() || d.equalsIgnoreCase("opsdesk")) {
            return new Miss("the description says no more than the name. Somebody who searches the registry should read there what Opsdesk does.",
                    "one line about what Opsdesk does", show(s.path("description")));
        }
        if (d.length() > 100) {
            return new Miss("the description is " + d.length() + " characters long, and a registry takes at most 100.", "at most 100 characters", d);
        }
        return null;
    }

    /** The first package: an OCI image over stdio. */
    static Miss pack(JsonNode s) {
        JsonNode list = s.path("packages");
        if (list.isMissingNode()) {
            return new Miss("server.json does not say yet how somebody can run Opsdesk on their own computer. That is packages.", "a list with one package", "no packages");
        }
        if (!list.isArray()) {
            return new Miss("packages is a list, also when there is only one package: square brackets around it.", "[ { ... } ]", show(list));
        }
        JsonNode p = list.path(0);
        if (!p.isObject()) {
            return new Miss("a package is described by an object with fields: registryType, identifier, transport and what it needs.", "[ { ... } ]", show(list));
        }
        if (!"oci".equals(text(p.path("registryType")))) {
            return new Miss("Opsdesk's package is a container image. The registry's word for that kind is oci, in small letters, in registryType.", "oci", show(p.path("registryType")));
        }
        String image = text(p.path("identifier"));
        if (!image.equals(IMAGE) && !image.startsWith(IMAGE + ":") && !image.startsWith(IMAGE + "@")) {
            return new Miss("identifier is the image's whole address: the registry's host, the owner, the image, and its tag.", IMAGE + ":" + text(s.path("version")),
                    image.isEmpty() ? show(p.path("identifier")) : image);
        }
        if (!image.startsWith(IMAGE + ":")) {
            return new Miss("identifier does not say which release of the image to take. For an image, the version is the tag behind a colon.",
                    IMAGE + ":" + text(s.path("version")), image);
        }
        if (p.has("version")) {
            return new Miss("a container image has no version field of its own: its tag says it already, and the registry refuses an entry with both.",
                    "no version inside the package", "version " + show(p.path("version")));
        }
        JsonNode t = p.path("transport");
        if (t.isMissingNode()) {
            return new Miss("the package does not say yet how a host talks to Opsdesk after it started the image. That is transport.", "transport, with a type", "no transport");
        }
        if (!t.isObject()) {
            return new Miss("transport is an object of its own, and the word goes into its field type. Look at the tide tables' entry once more.", "{ \"type\": ... }", show(t));
        }
        if (!"stdio".equals(text(t.path("type")))) {
            return new Miss("the image starts Opsdesk's stdio profile: it listens on no port, and talks over standard input and output. The transport's type says that.",
                    "stdio", show(t.path("type")));
        }
        return null;
    }

    /** The secret without which the image does not start: named, required, marked as a secret, and without a value. */
    static Miss env(JsonNode s) {
        JsonNode p = s.path("packages").path(0);
        JsonNode list = p.path("environmentVariables");
        if (list.isMissingNode()) {
            boolean outside = s.has("environmentVariables");
            return new Miss(outside ? "environmentVariables stands outside the package. It belongs to the package that needs it, next to transport."
                    : "with this entry, a host would start the image and Opsdesk would stop at once: nobody told the host that it needs " + SECRET
                            + ". A package lists such things in environmentVariables.",
                    "environmentVariables inside the package", outside ? "next to packages" : "(nothing)");
        }
        if (!list.isArray()) {
            return new Miss("environmentVariables is a list, also when there is only one variable: square brackets around it.", "[ { ... } ]", show(list));
        }
        JsonNode v = null;
        for (JsonNode x : list) {
            if (SECRET.equals(text(x.path("name")))) v = x;
        }
        if (v == null) {
            return new Miss("environmentVariables does not name the variable that Opsdesk reads. It stands in application.properties, at request-state-secret.", SECRET, show(list));
        }
        if (v.has("value") || v.has("default")) {
            return new Miss("the entry holds a value for " + SECRET + ", and everybody who can read the registry could read it. An entry only names a secret; the host "
                    + "asks its user for the value.", "no value and no default", "a " + (v.has("value") ? "value" : "default"));
        }
        if (s.toString().contains(KEY)) {
            return new Miss("server.json holds the key itself, and everybody who can read the registry could read it. An entry only names a secret; the host asks its user for the value.",
                    "the name " + SECRET + ", and no value anywhere", KEY + "...");
        }
        for (String flag : List.of("isRequired", "isSecret")) {
            JsonNode f = v.path(flag);
            if (f.isBoolean() && f.booleanValue()) continue;
            String why = f.isString() ? flag + " is a truth value: true, without quotes."
                    : flag.equals("isRequired") ? "Opsdesk does not start without " + SECRET + ", so the entry must say that it is required."
                    : SECRET + " seals the forms of chapter 3. Tell the host that it is a secret, so that it does not show or log the value.";
            return new Miss(why, flag + ": true", flag + ": " + (f.isMissingNode() ? "(nothing)" : f));
        }
        return null;
    }

    /** Where Opsdesk runs already. */
    static Miss remote(JsonNode s) {
        JsonNode list = s.path("remotes");
        if (list.isMissingNode()) {
            return new Miss("a host that only wants to reach the running Opsdesk does not find it yet. That is remotes, next to packages.", "a list with one address", "no remotes");
        }
        if (!list.isArray()) {
            return new Miss("remotes is a list, also when there is only one address: square brackets around it.", "[ { ... } ]", show(list));
        }
        JsonNode r = list.path(0);
        if (!"streamable-http".equals(text(r.path("type")))) {
            return new Miss("the running Opsdesk speaks Streamable HTTP. In an entry, the type of a remote is written streamable-http.", "streamable-http", show(r.path("type")));
        }
        if (!text(r.path("url")).replaceAll("/$", "").equals(REMOTE)) {
            return new Miss("url is the whole address that a client sends its requests to, with https:// and the path.", REMOTE, show(r.path("url")));
        }
        return null;
    }

    static final Pattern PAIR = Pattern.compile("(\"[^\"]*\"|'[^']*'|[^\\s=\"']+)=(\"(?:[^\"\\\\]|\\\\.)*\"|'[^']*'|\\S*)");

    static String unquoted(String s) {
        return s.length() > 1 && (s.startsWith("\"") && s.endsWith("\"") || s.startsWith("'") && s.endsWith("'")) ? s.substring(1, s.length() - 1) : s;
    }

    /** The labels of the image that a Dockerfile builds: in any spelling Docker accepts, and only those after the last FROM. */
    static Map<String, String> labels(String dockerfile) {
        var labels = new LinkedHashMap<String, String>();
        String joined = dockerfile.replaceAll("(?m)^[ \\t]*#.*$", "").replaceAll("\\\\[ \\t]*\\R(\\s*\\R)*", " ");
        for (String line : joined.split("\\R")) {
            String l = line.strip();
            if (l.matches("(?i)FROM\\s.*")) labels.clear();
            if (!l.matches("(?i)LABEL\\s.*")) continue;
            String rest = l.substring(5).strip();
            Matcher m = PAIR.matcher(rest);
            if (!m.lookingAt()) { // the old form: LABEL key value
                String[] kv = rest.split("\\s+", 2);
                if (kv.length == 2) labels.put(unquoted(kv[0]), unquoted(kv[1].strip()));
                continue;
            }
            do {
                labels.put(unquoted(m.group(1)), unquoted(m.group(2)));
            } while (m.find());
        }
        return labels;
    }

    static Miss label(JsonNode s) throws Exception {
        String dockerfile = Files.readString(Path.of("Dockerfile"));
        var labels = labels(dockerfile);
        String owner = labels.get(LABEL);
        if (owner == null) {
            boolean early = dockerfile.contains(LABEL) && dockerfile.lines().anyMatch(l -> l.strip().matches("(?i)LABEL\\s.*" + Pattern.quote(LABEL) + ".*"));
            return new Miss(early ? "the label stands before FROM, so it is not on the image. Each FROM starts a new image, and LABEL belongs below it."
                    : "nothing on the image says whose it is, so a registry cannot believe the entry. It reads the label " + LABEL + " from the image.",
                    "LABEL " + LABEL + " in the Dockerfile", labels.isEmpty() ? "no label" : "only " + String.join(", ", labels.keySet()));
        }
        if (!owner.equals(NAME)) {
            return new Miss("the image's label and the entry name two different servers, so a registry would refuse the entry. The label holds exactly what name says in server.json.",
                    NAME, owner.isEmpty() ? "(empty)" : owner);
        }
        return null;
    }

    static Miss versions(JsonNode s) throws Exception {
        String image = text(s.path("packages").path(0).path("identifier"));
        Matcher pom = Pattern.compile("<artifactId>opsdesk</artifactId>\\s*<version>([^<]*)</version>").matcher(Files.readString(Path.of("pom.xml")));
        var app = new Properties();
        app.load(new StringReader(Files.readString(Path.of("src/main/resources/application.properties"))));
        var all = new LinkedHashMap<String, String>();
        all.put("server.json", text(s.path("version")));
        all.put("the image's tag", image.substring(image.lastIndexOf(':') + 1));
        all.put("the pom", pom.find() ? pom.group(1).strip() : "");
        all.put("spring.ai.mcp.server.version", app.getProperty("spring.ai.mcp.server.version", "").strip());
        if (all.values().stream().distinct().count() == 1 && !text(s.path("version")).isEmpty()) return null;
        var seen = new ArrayList<String>();
        all.forEach((where, v) -> seen.add(where + ": " + (v.isEmpty() ? "(nothing)" : v)));
        return new Miss("one release has one version, and these four places do not agree yet.", "the same version in all four", String.join(", ", seen));
    }

    @Test
    void deprecatedAlias() {
        R.task("deprecated_alias", () -> {
            var m = client();
            JsonNode old = null, now = null;
            for (JsonNode t : m.call("tools/list").result().path("tools")) {
                if ("get_incident".equals(t.path("name").asString(""))) old = t;
                if ("incident_details".equals(t.path("name").asString(""))) now = t;
            }
            if (now == null) {
                R.fail("deprecated_alias", "tools/list shows no tool with the new name.", "incident_details", old == null ? "neither of the two names" : "only get_incident");
                return;
            }
            if (old == null) {
                R.fail("deprecated_alias", "the new name is there, but get_incident is gone. Every assistant and saved prompt that still calls it gets an error now. "
                        + "Keep the old name as well, until 2.0.0.", "get_incident and incident_details", "only incident_details");
                return;
            }
            String d = old.path("description").asString("").strip(), dNew = now.path("description").asString("").strip();
            if (!dNew.replaceAll("\\s+", " ").equals(ABOUT)) {
                R.fail("deprecated_alias", "incident_details does not have the description that get_incident had. By this text a model decides when to call the tool, and that did not change: "
                        + "only the name did.", ABOUT, dNew.isEmpty() ? "(nothing)" : dNew);
                return;
            }
            // The first sentence is the one that a person and a model read first. Any word for "old" will do there.
            if (!OLD.matcher(d.split("(?<=[.;:!])\\s", 2)[0]).find()) {
                R.fail("deprecated_alias", "a model or a person who looks at get_incident cannot see at once that this is the old name. Its description should begin with "
                        + "that, for example with the word Deprecated.", "Deprecated: ...", d.isEmpty() ? "(nothing)" : d);
                return;
            }
            if (!d.contains("incident_details") || !d.contains("2.0.0")) {
                R.fail("deprecated_alias", "get_incident's description says that it is old, but not " + (d.contains("incident_details") ? "until when it works."
                        : "what to use instead.") + " It names the new tool and the release in which the old name goes.", "incident_details and 2.0.0", d);
                return;
            }
            for (String id : List.of("INC-2041", "INC-2036", "INC-9999")) {
                var a = m.tool("get_incident", Map.of("id", id));
                var b = m.tool("incident_details", Map.of("id", id));
                if (!b.error().isMissingNode() || b.result().path("content").isEmpty() || Modern.text(b.result()).startsWith("Invalid arguments")) {
                    R.fail("deprecated_alias", "incident_details does not answer when it gets an id, as get_incident did. Only the name changes, not the argument.",
                            "an answer about " + id, b.last().toString());
                    return;
                }
                if (!a.result().path("content").equals(b.result().path("content")) || a.result().path("isError").asBoolean() != b.result().path("isError").asBoolean()) {
                    R.fail("deprecated_alias", "the two names do not give the same answer for " + id + ". The old one should hand its call on to the new one, and return "
                            + "everything that comes back, also links and errors.", b.result().path("content").toString(),
                            a.error().isMissingNode() ? a.result().path("content").toString() : a.error().toString());
                    return;
                }
            }
            for (String hint : List.of("readOnlyHint", "destructiveHint", "openWorldHint")) {
                boolean right = hint.equals("readOnlyHint");
                for (JsonNode t : List.of(now, old)) {
                    if (t.path("annotations").path(hint).asBoolean(!right) != right) {
                        R.fail("deprecated_alias", t.path("name").asString() + " does not have all the hints that the tool had before the change. Clients go by the hints: many ask "
                                + "a person before they call a tool that may change something. Give both names the same annotations.", hint + ": " + right, hint + ": " + show(t.path("annotations").path(hint)));
                        return;
                    }
                }
            }
            String version = m.call("server/discover").result().path("_meta").path("io.modelcontextprotocol/serverInfo").path("version").asString("");
            if (!"1.1.0".equals(version)) {
                R.fail("deprecated_alias", "both names work. Now release it: something was added and nothing removed, so this is 1.1.0, and Opsdesk still announces another "
                        + "version (spring.ai.mcp.server.version).", "1.1.0", version);
                return;
            }
            Miss places;
            try {
                places = versions(JsonMapper.builder().build().readTree(Files.readString(Path.of("server.json"))));
            } catch (JacksonException e) {
                places = new Miss("", "the same version in all four", "server.json is not valid JSON yet");
            }
            if (places != null) {
                R.fail("deprecated_alias", "both names work, and Opsdesk announces 1.1.0. A release has one version, in all four places, and they do not agree yet.", "1.1.0 in all four", places.actual());
                return;
            }
            R.pass("deprecated_alias", "incident_details is the new name. get_incident still gives the same answers, and says what to use instead and until when. Opsdesk "
                    + "announces 1.1.0.");
        });
    }
}
