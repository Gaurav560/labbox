package com.shop.check;

import java.io.File;
import java.io.FileReader;
import java.util.Properties;

import org.junit.jupiter.api.Test;

/** Chapter 1: the learner's answers.properties holds what the menu API really answered. */
class Ch01Check {

    static Properties answers() throws Exception {
        Properties p = new Properties();
        try (FileReader r = new FileReader("answers.properties")) {
            p.load(r);
        }
        return p;
    }

    /** One row for each value of the file, in the file's order: its name, the right answer, and where to look for it. */
    static void check(String task, String passMessage, String[]... rows) {
        R.task(task, () -> {
            if (!new File("answers.properties").exists()) {
                R.fail(task, "There is no file answers.properties in this chapter's folder any more. It must lie next to pom.xml, with this name.");
                return;
            }
            Properties p = answers();
            for (String[] row : rows) {
                String name = row[0], want = row[1], advice = row[2];
                String got = p.getProperty(name, "").trim();
                if (got.equalsIgnoreCase(want)) {
                    continue;
                }
                if (!p.containsKey(name)) {
                    R.fail(task, "answers.properties has no line " + name + "= any more. Check looks for the value under exactly this name.");
                } else if (got.isEmpty()) {
                    R.fail(task, name + " is still empty. " + advice);
                } else if (got.toLowerCase().contains(want.toLowerCase())) {
                    R.fail(task, name + ": the right answer is in there, but something else too. Write only the value after the =, without quotes.", want, got);
                } else if (got.matches("/menu/([5-9]|[1-9][0-9]+)")) {
                    R.fail(task, name + ": this is the answer to a later POST. Stop the server and start it again (that resets the menu), send the POST once, and write down its Location.", want, got);
                } else if (name.equals("status_after_delete") && got.equals("404")) {
                    R.fail(task, name + ": 404 is the answer once item 2 is gone, so this was not your first DELETE. Stop the server and start it again (that resets the menu), send the DELETE once, and read its first line.");
                } else {
                    // Without the right value: the page would show it, and the task is to read it from the answer.
                    R.fail(task, name + " is not what the server answered. " + advice);
                }
                return;
            }
            R.pass(task, passMessage);
        });
    }

    @Test
    void httpStatus() {
        check("http_status", "200 for found, 404 for not found, and JSON announced in Content-Type: you read a real HTTP response.",
                new String[] {"status_for_menu", "200", "Run curl -i localhost:8080/menu and read the number on the first line."},
                new String[] {"status_for_missing_item", "404", "Run curl -i localhost:8080/menu/42: the first line has the status."},
                new String[] {"content_type_for_menu", "application/json", "Look for the Content-Type line in the headers of curl -i localhost:8080/menu."});
    }

    @Test
    void httpMethods() {
        check("http_methods", "201 Created with a Location, then 204 No Content: you created and removed data with the right methods.",
                new String[] {"status_after_post", "201", "Send the POST from the lesson with curl -i and read the first line of the answer."},
                new String[] {"location_after_post", "/menu/4", "The Location header is in the headers of that same POST answer."},
                new String[] {"status_after_delete", "204", "Run curl -i -X DELETE localhost:8080/menu/2 and read the first line."});
    }
}
