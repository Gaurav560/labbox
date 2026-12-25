package com.shop.check;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** Reads the learner's application.properties when Spring did not find in it what a task asks for, and says which line is in the way. */
public final class Props {
    static final String FILE = "src/main/resources/application.properties";

    private Props() {}

    private static List<String> lines() throws IOException {
        return Files.exists(Path.of(FILE)) ? Files.readAllLines(Path.of(FILE)) : List.of();
    }

    /** Spring found no value for this property. known: a piece of the wanted value, by which the learner's own line is recognised. */
    static String slip(String property, String known) throws IOException {
        if (!Files.exists(Path.of(FILE))) {
            return "There is no file " + FILE + " in this chapter's folder, and Spring reads the settings from there.";
        }
        int number = 0;
        for (String line : lines()) {
            number++;
            String text = line.strip();
            String close = text.replaceAll("\\s", "").toLowerCase();
            String here = "Line " + number + " of application.properties ";
            boolean named = close.contains(property + "=") || close.contains(property + ":");
            if (text.startsWith("#") || text.startsWith("!")) {
                if (named && !close.substring(1).startsWith(property)) {
                    return here + "begins with " + text.charAt(0) + ", so all of it is a comment, the setting at its end too. Give the setting a line of its own.";
                }
                if (named) {
                    return here + "is still a comment, because it starts with " + text.charAt(0) + ". Spring skips such a line: take the " + text.charAt(0) + " away.";
                }
            } else if (text.equals(property) || text.matches("\\Q" + property + "\\E\\s*[=:]?")) {
                return here + "names " + property + ", but gives it no value. The value stands behind the equals sign.";
            } else if (named && !close.startsWith(property)) {
                return here + "holds two settings. The second one has become a part of the first one's value: each setting needs a line of its own.";
            } else if (close.contains(known.replaceAll("\\s", "").toLowerCase())) {
                return text.matches(".*[=:].*")
                        ? here + "sets \"" + text.split("[=:]", 2)[0].strip() + "\", and nothing in Spring or in this app reads a property of that name. In front of the equals sign goes the whole name: " + property + ", in small letters, with dots."
                        : here + "is not a setting yet. A setting is the property's name, an equals sign, and the value.";
            }
        }
        return "Nothing in " + FILE + " sets " + property + " yet. A setting is one line: the property's name, an equals sign, and the value.";
    }

    /** How often the file sets this property: the last line wins. */
    static long times(String property) throws IOException {
        return lines().stream().filter(l -> l.strip().matches("\\Q" + property + "\\E\\s*[=:].*")).count();
    }

    /** Spring found another text than the wanted one: the reason that can be seen in it, or null. */
    static String odd(String property, String wanted, String got) throws IOException {
        if (times(property) > 1) {
            return property + " stands in application.properties " + times(property) + " times, and then the last line wins. Keep one of them.";
        }
        if (wanted.equals(got.strip())) {
            return "The text is right, but there is a space after it, and Spring keeps that space as a part of the value. End the line right behind the last letter.";
        }
        if (wanted.equals(got.strip().replaceAll("^[\"']|[\"']$", ""))) {
            return "In a .properties file the quotes become part of the value. Write the text without quotes.";
        }
        if (got.startsWith(wanted) && got.contains("#")) {
            return "In a .properties file a comment needs a line of its own. Behind a value it becomes part of the value.";
        }
        if (got.startsWith(wanted) || got.endsWith(wanted)) {
            return "There is something more than the text: everything behind the first equals sign, up to the end of the line, is the value.";
        }
        return wanted.equalsIgnoreCase(got.strip()) ? "Almost: look at the capital and the small letters." : null;
    }
}
