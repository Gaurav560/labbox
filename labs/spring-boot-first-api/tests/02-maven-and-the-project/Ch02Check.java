package com.shop.check;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

import javax.xml.parsers.DocumentBuilderFactory;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class Ch02Check {
    @Autowired
    MockMvc mvc;

    /** The text of the first element with this name directly under the given parent. */
    static String child(Element parent, String name) {
        var nodes = parent.getChildNodes();
        for (int i = 0; i < nodes.getLength(); i++) {
            if (nodes.item(i) instanceof Element e && e.getTagName().equals(name)) {
                return e.getTextContent().trim();
            }
        }
        return "";
    }

    static Element project() throws Exception {
        Document pom = DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(new File("pom.xml"));
        return pom.getDocumentElement();
    }

    /** The line that keeps the Actuator out of the finished jar, or "". This check runs as a test, so it would not notice. */
    static String keptOutBy() throws Exception {
        var all = project().getElementsByTagName("dependency");
        for (int i = 0; i < all.getLength(); i++) {
            Element d = (Element) all.item(i);
            // Its partner spring-boot-starter-actuator-test belongs to the tests: there the line is right.
            if (child(d, "artifactId").contains("actuator") && !child(d, "artifactId").endsWith("-test")) {
                if ("test".equals(child(d, "scope"))) return "<scope>test</scope>";
                if ("true".equals(child(d, "optional"))) return "<optional>true</optional>";
            }
        }
        return "";
    }

    /** Is there a library with this name among the dependencies of the project itself? */
    static boolean inThePom(String artifactId) throws Exception {
        var all = project().getElementsByTagName("dependency");
        for (int i = 0; i < all.getLength(); i++) {
            Element d = (Element) all.item(i);
            if (child(d, "artifactId").equals(artifactId) && d.getParentNode().getParentNode() == d.getOwnerDocument().getDocumentElement()) {
                return true;
            }
        }
        return false;
    }

    /** Does this library stand in pom.xml between the marks of a comment? */
    static boolean inAComment(String artifactId) throws Exception {
        return Pattern.compile("<!--(?:(?!-->).)*<artifactId>\\s*" + artifactId + "\\s*</artifactId>", Pattern.DOTALL).matcher(Files.readString(Path.of("pom.xml"))).find();
    }

    @Test
    void addActuator() {
        R.task("add_actuator", () -> {
            var r = mvc.perform(get("/actuator/health")).andReturn().getResponse();
            String line = keptOutBy();
            if (!line.isEmpty()) {
                R.fail("add_actuator", "The Actuator is in pom.xml, but it has the line " + line + ". So Maven leaves it out of the finished jar, and curl would answer 404. Take that line out.");
            } else if (r.getStatus() == 200 && !inThePom("spring-boot-starter-webmvc") && !inThePom("spring-boot-starter-web")) {
                R.fail("add_actuator", "pom.xml has the Actuator now, but the web starter spring-boot-starter-webmvc is gone. Without it the finished app has no web server, and nobody answers curl at all. Keep that block as it was, and add one more for the Actuator.");
            } else if (r.getStatus() == 200 && r.getContentAsString().contains("UP") && !inThePom("spring-boot-starter-actuator")) {
                R.fail("add_actuator", "GET /actuator/health answers, but pom.xml has no dependency with the artifactId spring-boot-starter-actuator. The task is to add that library, and to write no Java for the endpoint.");
            } else if (r.getStatus() == 200 && r.getContentAsString().contains("UP")) {
                R.pass("add_actuator", "One dependency, and Spring Boot added a whole new endpoint: that is a starter plus auto-configuration at work.");
            } else {
                R.fail("add_actuator", "GET /actuator/health does not answer yet. " + (inThePom("spring-boot-actuator") ? "pom.xml has spring-boot-actuator, which is only one of the libraries behind it. The starter brings all of them: its name has the word starter in it."
                        : inAComment("spring-boot-starter-actuator") ? "The dependency is in pom.xml, but between <!-- and -->, and Maven skips everything there. Take those two marks away."
                        : "Add a dependency with artifactId spring-boot-starter-actuator to pom.xml, inside <dependencies>."), "200 {\"status\":\"UP\"}", String.valueOf(r.getStatus()));
            }
        });
    }

    @Test
    void projectIdentity() {
        R.task("project_identity", () -> {
            String artifact = child(project(), "artifactId");
            // The jar's name as Maven works it out (run_checks.sh passes it on), so ${project.artifactId} is fine too.
            String jar = System.getProperty("check.jar", "");
            if (!"shop-api".equals(artifact)) {
                R.fail("project_identity", "The project's own artifactId (the one right under <groupId>com.shop</groupId>, not the parent's) should be shop-api.", "shop-api", artifact);
            } else if (!"shop-api.jar".equals(jar)) {
                R.fail("project_identity", "The <finalName> inside <build> decides the jar's file name: make it shop-api" + (jar.endsWith(".jar.jar") ? ", without .jar. Maven adds that itself." : "."), "target/shop-api.jar", "target/" + jar);
            } else {
                R.pass("project_identity", "The project is called shop-api, and mvn package now builds target/shop-api.jar.");
            }
        });
    }
}
