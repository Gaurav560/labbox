package com.shop.check;

import java.util.ArrayList;
import java.util.List;

import ch.qos.logback.classic.Level;
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.core.env.Environment;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.web.servlet.MockMvc;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

import com.shop.stock.StockService;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
@ExtendWith(OutputCaptureExtension.class)
class Ch19Check {

    private static final String INCLUDE = "management.endpoints.web.exposure.include";

    @Autowired
    MockMvc mvc;
    @Autowired
    StockService stock;
    @Autowired
    JsonMapper json;
    @Autowired
    Environment env;

    MockHttpServletResponse ask(String path) throws Exception {
        return mvc.perform(get(path)).andReturn().getResponse();
    }

    /** What the setting says now, for the message: a typo in the list is easiest to see there. */
    String setting(String name) {
        String value = env.getProperty(name);
        return value == null ? name + " is not set" : name + " is now: " + value;
    }

    @Test
    void healthInfo() {
        R.task("health_info", () -> {
            String base = env.getProperty("management.endpoints.web.base-path", "/actuator");
            if (!base.equals("/actuator")) {
                R.fail("health_info", "The endpoints live below " + base + " now, because of management.endpoints.web.base-path in your settings. The lesson, and this check, look for them below /actuator. Take that line out.", "/actuator", base);
                return;
            }
            var health = ask("/actuator/health");
            var info = ask("/actuator/info");
            if (health.getStatus() == 404) {
                R.fail("health_info", "GET /actuator/health answers 404: expose health too. (" + setting(INCLUDE) + ")");
                return;
            }
            if (health.getStatus() != 200 || !"UP".equals(json.readTree(health.getContentAsString()).path("status").asString(""))) {
                R.fail("health_info", "GET /actuator/health should answer 200 with status UP.", "200, UP", health.getStatus() + " " + health.getContentAsString());
                return;
            }
            if (info.getStatus() != 200) {
                R.fail("health_info", "GET /actuator/info answers " + info.getStatus() + ": expose info as well as health over HTTP. (" + setting(INCLUDE) + ")");
                return;
            }
            JsonNode body = json.readTree(info.getContentAsString());
            String name = body.path("app").path("name").asString("");
            if (!name.equals("Shop API")) {
                String why = body.isEmpty() && env.getProperty("info.app.name") != null ? "The info endpoint is still empty: switch on the contributor that shows your own info. properties."
                        : !name.isEmpty() && !name.contains("Shop API") ? "The info endpoint shows a name, but another one: " + name + "."
                        : name.contains("Shop API") ? "The name has something around it: a value in application.properties is written without quotes, and a comment needs a line of its own."
                        : "The info endpoint does not show the name Shop API under app, name: set info.app.name, and switch on the contributor that shows your own info. properties.";
                R.fail("health_info", why, "{\"app\":{\"name\":\"Shop API\"}}", info.getContentAsString());
                return;
            }
            List<String> others = new ArrayList<>(json.readTree(ask("/actuator").getContentAsString()).path("_links").propertyNames());
            others.removeIf(link -> link.equals("self") || link.startsWith("health") || link.startsWith("info"));
            if (!others.isEmpty()) {
                R.fail("health_info", "Health and info answer, but so do " + String.join(", ", others) + ". Strangers could read them: name only the two endpoints you need. (" + setting(INCLUDE) + ")");
                return;
            }
            R.pass("health_info", "Health for the load balancer and info for people: Actuator answers both, and nothing else, configured with properties only.");
        });
    }

    /** What StockService wrote while it ran: log lines, and lines printed without a logger. */
    private record Written(boolean taken, List<ILoggingEvent> lines, boolean printed) {}

    private Written take(String sku, CapturedOutput output) {
        ListAppender<ILoggingEvent> lines = new ListAppender<>();
        lines.start();
        Logger root = (Logger) LoggerFactory.getLogger(org.slf4j.Logger.ROOT_LOGGER_NAME);
        int before = output.getAll().length();
        root.addAppender(lines);
        boolean taken;
        try {
            taken = stock.take(sku);
        } finally {
            root.detachAppender(lines);
        }
        // The console shows every log line once, in whatever form (as JSON, or in a pattern of the learner's own). One more: somebody printed it.
        long shown = output.getAll().substring(before).lines().filter(line -> line.toLowerCase().contains("stock") && line.contains(sku)).count();
        long logged = lines.list.stream().map(ILoggingEvent::getFormattedMessage).filter(text -> text.contains(sku)).count();
        boolean printed = shown > logged;
        return new Written(taken, List.copyOf(lines.list), printed);
    }

    @Test
    void logWarning(CapturedOutput output) {
        R.task("log_warning", () -> {
            String wanted = "Out of stock: SAM-1";
            Written samosa = take("SAM-1", output);
            Written kulfi = take("KUL-1", output);
            if (samosa.taken() || !kulfi.taken()) {
                R.fail("log_warning", "take(...) must still answer as before: false for SAM-1, which is out of stock, and true for KUL-1.", "false, true", samosa.taken() + ", " + kulfi.taken());
                return;
            }
            if (samosa.lines().isEmpty()) {
                R.fail("log_warning", samosa.printed() ? "The message is still printed with System.out.println. Log it with an SLF4J Logger instead."
                        : "Taking SAM-1, which is out of stock, wrote no log line at the level that is switched on (INFO and above).");
                return;
            }
            ILoggingEvent line = samosa.lines().stream().filter(l -> l.getFormattedMessage().equals(wanted)).findFirst().orElse(samosa.lines().getFirst());
            String logger = line.getLoggerName();
            if (!line.getFormattedMessage().equals(wanted)) {
                R.fail("log_warning", "The log line has another text.", wanted, line.getFormattedMessage());
            } else if (line.getLevel() != Level.WARN) {
                R.fail("log_warning", "The line is written at level " + line.getLevel() + ". Something unusual that someone may want to know is a warning.", "WARN", line.getLevel().toString());
            } else if (!logger.equals(StockService.class.getName())) {
                R.fail("log_warning", "The line names the wrong class: the logger must be made with StockService.class.", StockService.class.getName(), logger);
            } else if (line.getArgumentArray() == null || !line.getMessage().contains("{}")) {
                R.fail("log_warning", "The line is right, but its text is put together before the logger is called. Write {} where the sku belongs, and give the sku as the next argument.");
            } else if (samosa.lines().size() > 1) {
                R.fail("log_warning", "One samosa must write one line, and it wrote " + samosa.lines().size() + ".");
            } else if (samosa.printed()) {
                R.fail("log_warning", "The log line is there, and the message is still printed with System.out.println as well. Remove the println.");
            } else if (!kulfi.lines().isEmpty()) {
                R.fail("log_warning", "Taking KUL-1, which is in stock, also writes a line: " + kulfi.lines().getFirst().getFormattedMessage() + ". Log only when nothing is left.");
            } else {
                R.pass("log_warning", "A WARN line with a timestamp, the thread and the class: something a log search or an alert can find.");
            }
        });
    }
}
