package com.opsdesk.check;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Chapter 11: a registry entry whose versions agree, and a rename that breaks nobody. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
class Ch28Check {

    static final int PORT = Ports.free();
    static final FakeAuth AUTH = new FakeAuth();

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

    static String group(String text, String regex) {
        Matcher m = Pattern.compile(regex, Pattern.MULTILINE).matcher(text);
        return m.find() ? m.group(1).strip() : "";
    }

    @Test
    void serverJson() {
        R.task("server_json", () -> {
            JsonNode s;
            try {
                s = JsonMapper.builder().build().readTree(Files.readString(Path.of("server.json")));
            } catch (Exception e) {
                R.fail("server_json", "server.json is not valid JSON: " + e.getMessage());
                return;
            }
            String name = s.path("name").asString("");
            if (!s.path("$schema").asString("").endsWith("server.schema.json") || !name.matches("[a-z0-9.-]+\\.[a-z]+/[a-z0-9._-]+")) {
                R.fail("server_json", "server.json needs the registry's $schema, and a reverse-DNS name for a domain you own, like cloud.kaveri/opsdesk "
                        + "(kaveri.cloud, reversed, then the server).", "cloud.kaveri/opsdesk", name);
                return;
            }
            String version = s.path("version").asString("");
            JsonNode pkg = s.path("packages").path(0);
            String image = pkg.path("identifier").asString("");
            if (!"oci".equals(pkg.path("registryType").asString()) || !image.contains(":") || !"stdio".equals(pkg.path("transport").path("type").asString())) {
                R.fail("server_json", "describe the container image as a package: registryType oci, identifier registry/namespace/repository:tag, transport stdio.",
                        "ghcr.io/kaveri-cloud/opsdesk:" + version, pkg.toString());
                return;
            }
            if (!"streamable-http".equals(s.path("remotes").path(0).path("type").asString()) || !s.path("remotes").path(0).path("url").asString("").startsWith("https://")) {
                R.fail("server_json", "describe the running server too: remotes with type streamable-http and its https URL.", "https://opsdesk.kaveri.cloud/mcp",
                        s.path("remotes").toString());
                return;
            }
            String pom = group(Files.readString(Path.of("pom.xml")), "<artifactId>opsdesk</artifactId>\\s*<version>([^<]+)</version>");
            String app = group(Files.readString(Path.of("src/main/resources/application.properties")), "^spring\\.ai\\.mcp\\.server\\.version=(.*)$");
            String tag = image.substring(image.lastIndexOf(':') + 1);
            if (!version.equals(pom) || !version.equals(app) || !version.equals(tag)) {
                R.fail("server_json", "one release, one version: server.json's version, the image tag, the pom's version and spring.ai.mcp.server.version must agree.",
                        version + " everywhere", "server.json " + version + ", image tag " + tag + ", pom " + pom + ", server " + app);
                return;
            }
            String label = group(Files.readString(Path.of("Dockerfile")), "^LABEL io\\.modelcontextprotocol\\.server\\.name=\"([^\"]+)\"");
            if (!name.equals(label)) {
                R.fail("server_json", "the registry checks an image's owner by its label: LABEL io.modelcontextprotocol.server.name=\"" + name + "\" in the Dockerfile.",
                        name, label.isEmpty() ? "(no label)" : label);
                return;
            }
            R.pass("server_json", name + " " + version + ": an OCI image with its ownership label and a remote URL, every version in agreement.");
        });
    }

    @Test
    void deprecatedAlias() {
        R.task("deprecated_alias", () -> {
            var m = client();
            JsonNode oldTool = null, newTool = null;
            for (JsonNode t : m.call("tools/list").result().path("tools")) {
                if ("get_incident".equals(t.path("name").asString())) oldTool = t;
                if ("incident_details".equals(t.path("name").asString())) newTool = t;
            }
            if (newTool == null) {
                R.fail("deprecated_alias", "there is no incident_details yet: rename get_incident's tool.");
                return;
            }
            if (oldTool == null) {
                R.fail("deprecated_alias", "get_incident is gone: every client and saved prompt that uses it just broke. Keep it as an alias until 2.0.0.");
                return;
            }
            String d = oldTool.path("description").asString("");
            if (!d.startsWith("Deprecated") || !d.contains("incident_details") || !d.contains("2.0.0")) {
                R.fail("deprecated_alias", "get_incident's description should start with Deprecated, name incident_details, and say when it goes (2.0.0).",
                        "Deprecated: use incident_details ... removed in Opsdesk 2.0.0.", d);
                return;
            }
            String a = Modern.text(m.tool("get_incident", Map.of("id", "INC-2041")).result());
            String b = Modern.text(m.tool("incident_details", Map.of("id", "INC-2041")).result());
            if (a.isEmpty() || !a.equals(b)) {
                R.fail("deprecated_alias", "the alias must answer exactly as the new tool does: call incidentDetails(id).", b, a);
                return;
            }
            String version = m.call("server/discover").result().path("_meta").path("io.modelcontextprotocol/serverInfo").path("version").asString("");
            if (!"1.1.0".equals(version)) {
                R.fail("deprecated_alias", "a new tool, nothing removed: a minor release. Opsdesk should say 1.1.0 (spring.ai.mcp.server.version, the pom, "
                        + "server.json).", "1.1.0", version);
                return;
            }
            R.pass("deprecated_alias", "incident_details is the new name, get_incident still answers the same and says when it goes, and Opsdesk "
                    + "announces 1.1.0.");
        });
    }
}
