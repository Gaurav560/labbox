import java.io.IOException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * What beginners write out of habit, from another language or from a maths book, or with one letter wrong, and one plain
 * sentence for each. For these javac's own words lead somewhere else. Every sentence begins with a space; "" means none.
 */
class Slips {
    static final Set<String> KEYWORDS = new TreeSet<>(List.of("return", "for", "if", "else", "while", "int", "double", "boolean", "char", "void", "static", "public", "private", "final", "new",
            "switch", "case", "break", "class", "import", "package", "throw", "try", "catch", "record", "enum", "interface", "extends", "implements", "throws"));
    /** Written with a capital letter these are names of their own. */
    static final Set<String> CLASSES_TOO = Set.of("Double", "Boolean", "Void", "Record", "Enum", "Class", "Package");
    static final Set<String> CLASSES = new TreeSet<>(List.of("String", "System", "Math", "Integer", "Double", "Character", "Boolean", "Override", "Exception", "RuntimeException", "IllegalArgumentException",
            "IllegalStateException", "NumberFormatException", "NullPointerException", "ArithmeticException", "IndexOutOfBoundsException", "UnsupportedOperationException", "IOException", "NoSuchFileException"));
    static final Set<String> OF_MATH = Set.of("round", "abs", "sqrt", "pow", "max", "min", "floor", "ceil");

    /** What other languages call it, and Java's name. The first word is the kind of thing in front of the dot. */
    static final Map<String, String> ALSO_CALLED = Map.ofEntries(
            Map.entry("String lower", "toLowerCase()"), Map.entry("String tolower", "toLowerCase()"), Map.entry("String lowercase", "toLowerCase()"),
            Map.entry("String upper", "toUpperCase()"), Map.entry("String toupper", "toUpperCase()"), Map.entry("String uppercase", "toUpperCase()"),
            Map.entry("String len", "length()"), Map.entry("String includes", "contains( )"), Map.entry("String has", "contains( )"), Map.entry("String find", "indexOf( )"),
            Map.entry("Character lower", "toLowerCase( )"), Map.entry("Character tolower", "toLowerCase( )"), Map.entry("Character upper", "toUpperCase( )"), Map.entry("Character toupper", "toUpperCase( )"),
            Map.entry("List append", "add( )"), Map.entry("List push", "add( )"), Map.entry("List insert", "add( )"), Map.entry("List put", "add( )"), Map.entry("List len", "size()"), Map.entry("List last", "getLast()"), Map.entry("List first", "getFirst()"), Map.entry("List includes", "contains( )"),
            Map.entry("Map contains", "containsKey( )"), Map.entry("Map has", "containsKey( )"), Map.entry("Map haskey", "containsKey( )"), Map.entry("Map includes", "containsKey( )"),
            Map.entry("Files readlines", "readAllLines( )"), Map.entry("Files read", "readAllLines( )"), Map.entry("Double parse", "parseDouble( )"), Map.entry("Integer parse", "parseInt( )"),
            Map.entry("Map add", "put( )"), Map.entry("Map set", "put( )"), Map.entry("Map insert", "put( )"), Map.entry("Map keys", "keySet()"), Map.entry("Map items", "entrySet()"), Map.entry("Map entries", "entrySet()"));

    /** Methods that stand behind the name of a class, and that beginners write alone or behind a value. */
    static final Map<String, String> HOME = Map.of("parseDouble", "Double", "parseInt", "Integer", "format", "String", "exit", "System", "readAllLines", "Files", "writeString", "Files");
    /** The class that goes with a plain type. */
    static final Map<String, String> BOX = Map.of("double", "Double", "int", "Integer", "long", "Long", "char", "Character", "boolean", "Boolean");

    /** A line without what stands in its quotes, and without a comment at its end. */
    static String bare(String line) {
        return line.replaceAll("\"(\\\\.|[^\"\\\\])*\"", "\"\"").replaceAll("'(\\\\.|[^'\\\\])'", "' '").replaceAll("//.*", "").strip();
    }

    static boolean has(String text, String pattern) {
        return Pattern.compile(pattern).matcher(text).find();
    }

    /** For any compile error. first: what javac says, line: the source line it shows, file: the file it names. */
    static String inLine(String first, String line, String file) {
        String bare = bare(line), type = file.replaceAll(".*/|\\.java$", ""), source = text(file);
        boolean syntax = first.contains("expected") || first.startsWith("illegal start") || first.startsWith("not a statement") || first.startsWith("unclosed");
        if (first.startsWith("illegal character: '#'")) return " A comment starts with // in Java.";
        Matcher sign = Pattern.compile("illegal character: '(?:\\\\u([0-9a-f]{4})|(.))'").matcher(first);
        if (sign.find()) return sign(sign.group(1) == null ? sign.group(2).charAt(0) : (char) Integer.parseInt(sign.group(1), 16));
        if (syntax && has(bare, "\\w\\s*\\*\\*\\s*\\w")) return POWER;
        if (first.contains("';' expected") && has(bare, "[\\w)]\\s+x\\s+[\\w(]") && !has(bare, "\\b(int|long|double|float|char|boolean|String|var)\\s+x\\b")) return " To multiply, write *.";
        if (has(bare, "\\belif\\b")) return " Java has no elif. It writes else if ( ).";
        if (syntax && (has(bare, "[\\w)\\]'\"]\\s+(and|or)\\s+[\\w(!'\"]") || has(bare, "\\bnot\\s+[\\w(]"))) return " Java has signs for these words: && means and, || means or, ! means not.";
        if (first.contains("operator '!'") && has(bare, "[^=!<>]=!")) return " Not equal is written !=.";
        if (syntax && has(bare, "\\w\\s*<>\\s*\\w")) return " Not equal is written !=.";
        if (syntax && has(bare, "(&&|\\|\\|)\\s*([<>]|[=!]=)")) return " On each side of && and || stands a whole question, with something in front of its sign too: x < 1 || x > 9.";
        if (bare.matches("(?i)for ?each\\b.*")) return " The word is for, also when the loop takes one item after the other: for (char c : letters).";
        if (bare.matches("for\\s*\\(?\\s*(\\w+\\s+)?\\w+\\s+in\\b.*")) return " Java has no word in. One kind of loop counts, for (int i = 0; i < 3; i++), and one takes the items one by one, for (char c : letters).";
        if (bare.matches("(\\}\\s*)?(if|else|for|while)\\b.*:")) return " Java has no colon there. The lines that belong together stand between { and }.";
        if (syntax && has(bare, "[\\w)]\\s+in\\s+[\\w\"(\\[]")) return " Java has no word in. To ask whether something is in there, a text has indexOf( ), and a list has contains( ).";
        if (has(bare, "\\d\\.\\.+\\w")) return " Java has no 1..n. A loop counts by itself: for (int i = 0; i < 3; i++).";
        if (first.startsWith("-> expected")) return " The arrow of a lambda is written ->.";
        if (bare.matches("return\\s+if\\b.*") && syntax) return " An if has no value that could come back. Write the return inside it, one for each way.";
        if (syntax && has(bare, "\\d\\s*%\\s*[;)]")) return " % is no percent sign in Java: it gives what is left over in a division.";
        if (syntax && has(bare, "(?<![-+])[-+*/]\\s*;")) return " Something is missing there: behind the last sign stands nothing.";
        if (syntax && has(bare, "\\(\\s*,|,\\s*\\)")) return " Something is missing beside the comma. (A text stands in double quotes.)";
        if (first.contains("';' expected") && has(bare, "\\d,\\d+\\s*;")) return " A number with decimals has a dot in it, not a comma: 10.0.";
        if (syntax && has(bare, "\\bf\"\"")) return " Java has no f in front of a text. Join the pieces with +, or use String.format( ).";
        if (has(bare, "\"\"\\s*%\\s*\\(")) return " Java fills a pattern with String.format( ): first the pattern, then the values, with commas between them.";
        if (first.startsWith("no suitable method found for format(") && !first.contains("format(String")) return " The pattern goes into the brackets too, as the first thing: String.format(pattern, values).";
        if (first.contains("PrintStream cannot be converted to String")) return " printf prints. String.format gives the finished text back.";
        if (syntax && has(bare, "[=(]\\s*[A-Z]\\w*<[^<>]*>\\s*\\(")) return " The word new is missing in front of it.";
        if (first.startsWith("not a statement") && has(bare, "(^|[)}\\s])(skip|next|pass)\\s*;")) return " To go on with the next lap of a loop, Java says continue.";
        if (has(bare, "\\bcatch\\s*\\(\\s*\\w+\\s*\\)")) return " The exception needs a name there, like every parameter: catch (NumberFormatException e).";
        if (bare.matches("(public|private|protected|static)\\b.*\\)\\s*throw\\b.*")) return " In the first line of a method the word is throws, with an s.";
        Matcher plain = Pattern.compile("\\b(double|int|long|char|boolean)(\\.|::)\\w").matcher(bare);
        if ((first.startsWith("class expected") || first.startsWith("invalid method reference")) && plain.find()) return " " + plain.group(1) + " has no methods. The class with these methods is called " + BOX.get(plain.group(1)) + ".";
        Matcher promise = Pattern.compile("(Map|List|Set) is abstract; cannot be instantiated").matcher(first);
        if (promise.find()) return " " + promise.group(1) + " is only a promise, an interface. new " + (promise.group(1).equals("List") ? "ArrayList" : "Hash" + promise.group(1)) + "<>() makes a real one.";
        if (first.matches("illegal initializer for \\w*Map<.*")) return " Braces hold the values of an array. new HashMap<>() makes an empty map.";
        if (first.startsWith("no suitable method found for readAllLines(String")) return " readAllLines wants a path and not a text. The path comes in already, in the brackets of the method.";
        if (first.startsWith("no suitable method found for split(char")) return " split wants a text, in double quotes, also for one single character.";
        if (first.startsWith("method toString in class Object cannot be applied")) return " String.valueOf( ) makes a text of a number.";
        if (first.startsWith("method merge in ")) {
            return has(source, "\\b(Hash|Tree)?Map\\s+\\w+\\s*[=;]") ? " Java does not know what is in that map: name both types in angle brackets, like Map<String, Double>."
                    : " merge wants three things: the key, the value, and what to do when the key has a value already, like Double::sum.";
        }
        if (bare.matches("(\\}\\s*)?(if|while|for)\\b.*\\bthen\\b.*")) return " Java has no word then: right behind the closing bracket comes {.";
        if (first.startsWith("while expected")) return " The word do begins a loop of another kind, and that one ends in while ( ). Behind the brackets of a for or a while comes only {.";
        if (first.startsWith("not a statement") && bare.matches("[\\w.\\[\\]]+\\s*==[^=].*")) return " One = stores a value. == only asks whether two are equal.";
        if (syntax && bare.matches("(final\\s+)?(int|long|double|String|boolean|char|var)\\s+\\w+\\s*==.*")) return " One = stores a value. == asks whether two are equal.";
        if (bare.matches("(const|let|val)\\b.*") && (syntax || first.contains("(class "))) return " Java has no word " + bare.split("\\W")[0] + " for that. A new variable begins with its type, like int age = 7.";
        Matcher loop = Pattern.compile("for\\s*\\(\\s*(\\w+)\\s*=[^=].*").matcher(bare);
        if (loop.matches() && first.contains("(variable " + loop.group(1) + ")")) return " The variable of a for needs its type in front of its name too: int " + loop.group(1) + ".";
        if (first.startsWith("bad initializer for")) return " The variable of this loop needs its type in front of its name.";
        if (syntax && bare.matches("case\\b.*->\\s*return\\b.*")) return " Behind the arrow of a case stands the value alone, without return. (The return stands once, in front of switch.)";
        if (syntax && bare.matches("(\\}\\s*)?else\\s+(?!if\\b|return\\b|throw\\b)[^{;]*\\breturn\\b.*")) return " else has no question of its own. For one more question, write else if ( ).";
        String declared = declaration(first, bare, type, source);
        if (!declared.isEmpty()) return declared;
        if (has(bare, "\\bprint(ln|f)?\\s+[\\w\"]")) return " What is printed stands in round brackets: System.out.println( ).";
        String word = syntax ? misspelt(bare, source) : "";
        if (!word.isEmpty()) return word;
        if (first.startsWith("'.class' expected") || first.startsWith("')' or ',' expected")) {
            if (has(bare, "\\b(int|double|long|char|boolean)\\s*\\(")) return " To turn a value into another type, the brackets stand around the type and not around the value: (int) value.";
            if (!bare.matches("(public|private|protected|static|record|case)\\b.*|.*\\{") && has(bare, "\\w\\(([^()]*,\\s*)?(int|double|long|char|boolean|String)(\\[\\])?\\s+\\w")) {
                return " In a call stand only the values, without their types. The types belong in the first line of the method.";
            }
        }
        if (syntax && has(bare, "\\w\\.\\w+\\s+\"\"")) return " What a method gets stands in round brackets behind its name.";
        long open = bare.chars().filter(c -> c == '(').count(), closed = bare.chars().filter(c -> c == ')').count();
        if (syntax && bare.matches("for\\b[^;]*;[^;]*;[^;]*;\\s*\\).*")) return " Behind the last part of a for stands no semicolon.";
        boolean goesOn = bare.matches("\\..*|.*[(,]|.*->\\s*\\{");  // a call over several lines closes further down
        if (first.matches("'\\)'( or ',')? expected.*") && open > closed && !goesOn) return " A round bracket opens on this line and never closes: a ) is missing.";
        if (syntax && closed > open && bare.matches("\\w.*") && !bare.startsWith("new ")) return " Is there one closing bracket ) too many on this line?";
        if (first.startsWith("not a statement") && bare.matches("(\\w+\\s+)?\\d+[A-Za-z_]\\w*\\s*=.*")) return " A name cannot begin with a digit.";
        if (first.startsWith("statements not expected outside")) return " That line stands outside every method. Look at the braces above it: is a { missing there, or is there one } too many?";
        if (first.startsWith("invalid method declaration")) return " In front of a method's name stands the type of what comes back, or void for nothing. (Only a constructor has none, and its name is exactly the name of its class.)";
        if (first.startsWith("missing method body") && has(source, "\\binterface\\s+" + type + "\\b")) return " A promise of an interface is always public: take private away.";
        if (first.startsWith("missing method body")) return " Is there a semicolon behind the round brackets of that first line? Take it out: there the { follows.";
        if (first.startsWith("incompatible types: missing return value")) return " The first line of the method promises a value, so a value has to stand behind return.";
        if (first.matches("incompatible types: <null> cannot be converted to (int|long|double|char|boolean)")) return " null means no object at all. A plain " + first.replaceAll(".* ", "") + " always has a value.";
        if (first.startsWith("incompatible types: String cannot be converted to char")) return " One character stands in single quotes, like 'a'. Double quotes make a text.";
        Matcher turned = Pattern.compile("(\\w+)\\s*=\\s*this\\.(\\w+)\\s*;").matcher(bare);
        if (first.contains("might not have been initialized") && turned.matches() && turned.group(1).equals(turned.group(2))) return " That is the wrong way round. What stands on the left of = gets the value: the field, with this. in front.";
        if (first.contains("might not have been initialized") && has(source, "\\brecord\\s+" + type + "\\b") && has(source, "\\b" + type + "\\s*\\(\\s*\\w+\\s+\\w+[^)]*\\)\\s*\\{(?![^{]*\\{\\s*\\})")) {
            return " A constructor with round brackets has to store every value itself, with this. in front of the name. Without the brackets Java does it for you.";
        }
        if (first.startsWith("constructor is not canonical")) return " The short constructor of a record has no round brackets behind its name.";
        Matcher into = Pattern.compile("incompatible types: String cannot be converted to ([A-Z]\\w*)").matcher(first);
        if (into.find() && has(text(into.group(1) + ".java"), "\\benum\\s+" + into.group(1) + "\\b") || first.startsWith("enum classes may not be instantiated")) {
            return " The values of an enum are there already. valueOf( ) finds the one with that name.";
        }
        if (into.find(0) && into.group(1).equals("Path")) return " A text is no path yet: Path.of( ) makes one of it.";
        Matcher replace = Pattern.compile("no suitable method found for replace\\(([^)]*)\\)").matcher(first);
        if (replace.find()) return replace.group(1).contains(",") ? " replace takes two texts or two chars, not one of each." : " replace wants two things: what it looks for, and what it puts in its place.";
        if (first.startsWith("compact source file does not have main method")) return " Something stands outside the class there. Every method belongs between the { of the class and its last }.";
        Matcher loses = Pattern.compile("incompatible types: possible lossy conversion from (\\w+) to (\\w+)").matcher(first);
        if (loses.find() && bare.startsWith("return")) {
            return " The first line of the method promises " + L.article(loses.group(2)) + ", and this is " + L.article(loses.group(1)) + "."
                    + (loses.group(1).equals("long") ? " (int) in front of it makes an int of it." : "");
        }
        if (loses.find(0)) {
            String from = loses.group(1), to = loses.group(2);
            if (to.equals("float")) return " Numbers with decimals are doubles in Java. Write double in place of float.";
            if (from.equals("double") && to.matches("int|long")) return " " + L.article(to).replace("a", "A") + " has no room for decimals, and a double comes here. If the decimals count, make the variable a double.";
            if (from.equals("long") && to.equals("int")) return " The value is a long, a bigger kind of whole number. (int) in front of it makes an int of it.";
        }
        Matcher lists = Pattern.compile("List<(\\w+)> cannot be converted to (\\w+)(\\[\\])?$").matcher(first);
        if (lists.find() && lists.group(1).equals(lists.group(2))) {
            return lists.group(3) != null ? " That is a list, not an array: write List<" + lists.group(1) + "> in front of the name." : " That is a whole list, and one single value belongs here.";
        }
        Matcher map = Pattern.compile("Map<[^;=]*>\\s+(\\w+)").matcher(source);
        boolean asArray = map.find() && has(bare, "\\b" + map.group(1) + "\\[");  // totals[category]: that one has its own sentence
        if (first.matches("incompatible types: String cannot be converted to (int|double)") && has(bare, "\\w\\[\\w+\\]") && !asArray) {
            return " That is a text, also when it is made of digits. " + (first.endsWith("int") ? "Integer.parseInt( )" : "Double.parseDouble( )") + " reads the number out of it.";
        }
        if (first.matches("incompatible types: (int|long) cannot be converted to Double")) return " Write double, in small letters: it takes a whole number too.";
        Matcher missing = Pattern.compile("package (\\w+) does not exist").matcher(first);
        if (missing.find() && near(missing.group(1), "System") && !missing.group(1).equalsIgnoreCase("System")) return " Did you mean System?";
        return "";
    }

    static final String POWER = " Java has no sign for \"to the power of\": write r * r, or Math.pow(r, 2).";

    /** A sign that no keyboard has, or that means nothing to Java. */
    static String sign(char c) {
        if ("\u2018\u2019\u201c\u201d\u201e\u00ab\u00bb".indexOf(c) >= 0) return "";  // the quotes of a document have their own sentence
        if ("\u00b2\u00b3".indexOf(c) >= 0) return POWER;
        String write = c == '\u00d7' ? "*" : c == '\u00f7' ? "/" : c == '\u2013' || c == '\u2014' || c == '\u2212' ? "-" : c == '\u2264' ? "<=" : c == '\u2265' ? ">=" : c == '\u2260' ? "!=" : "";
        return write.isEmpty() ? " Java does not know that sign. If it is copied from somewhere, type the line on your keyboard." : " In a program that sign is written " + write + ".";
    }

    /** The first line of a class, an interface, an enum, a field or a method. type: the name of the file, source: what is in it. */
    static String declaration(String first, String bare, String type, String source) {
        if (first.startsWith("'{' expected")) {
            for (String w : bare.split("\\W+")) {
                if (near(w, "implements")) return " Did you mean implements?";
                if (near(w, "extends")) return " Did you mean extends?";
            }
            Matcher m = Pattern.compile("\\b(interface|class|enum)\\s+\\w+\\s*([(;])").matcher(bare);
            if (m.find()) return m.group(2).equals("(") ? " Round brackets do not belong behind the name of " + L.article(m.group(1)) + ": there comes the {." : " Behind the name comes a { and not a semicolon.";
        }
        if (first.startsWith("enum constant expected")) return " The names of an enum stand there without quotes.";
        if (first.startsWith("',', '}', or ';' expected")) return " The names of an enum have commas between them, and a semicolon behind the last one. A name has no space in it: _ takes its place.";
        if (first.startsWith("'(' or '[' expected")) return " Behind new and the name stand round brackets, also when nothing goes in.";
        if (first.contains("';' expected") || first.startsWith("'(' expected")) {
            if (has(bare, "\\brecord\\s+\\w+\\s*\\{")) return " A record names its values in round brackets behind its own name, like record Point(int x, int y).";
            if (!has(bare, "\\b(class|interface|enum)\\b") && bare.matches("(@\\w+\\s+)?(public|private|protected|static)\\b[^(=;]*\\{")) return " Round brackets belong behind the name of a method, also when nothing goes in.";
            if (bare.matches("(@\\w+\\s+)?(public|private|protected|static)\\b[^=;]*\\w<\\w+>\\s*\\(.*")) return " The blank, <T>, stands in front of what comes back, not behind the name.";
            if (first.contains("';'") && bare.matches("(@\\w+\\s+)?(public|private|protected|static)\\b[^=;]*\\w\\s*\\([^()]*\\)\\s*\\{?")) return " A method cannot stand inside another one: is a closing } missing in the method above?";
        }
        if (first.startsWith("<identifier> expected")) {
            if (bare.matches("((public|private|protected|static|final)\\s+)+\\w+\\s*(=.*)?;")) return " Its type is missing: it stands in front of the name, like double or String.";
            if (bare.matches("\\w+\\s*\\(\\s*\\)\\s*;")) return " In front of the name stands the type of what comes back. (Or is it a call? A call stands inside a method.)";
        }
        Matcher made = Pattern.compile("(?:public|private|protected)?\\s*(\\w+)\\s*\\(.*").matcher(bare);
        if (first.startsWith("invalid method declaration") && made.matches() && made.group(1).equalsIgnoreCase(type)) return " A constructor is called exactly like its class, capital letters included: " + type + ".";
        return "";
    }

    /** A file of the learner's without its comments and texts, or an empty text. */
    static String text(String file) {
        try {
            return L.folder == null || !Files.isRegularFile(L.folder.resolve(file)) ? "" : L.source(file);
        } catch (IOException | java.nio.file.InvalidPathException e) {
            return "";
        }
    }

    /** One of Java's words with a capital letter, or with one slip in it. */
    static String misspelt(String bare, String source) {
        for (String w : bare.split("\\W+")) {
            if (!w.isEmpty() && !w.matches("[A-Z][A-Z_]+") && !has(bare, "\\b(class|new)\\s+" + w + "\\b") && text(w + ".java").isEmpty() && !KEYWORDS.contains(w) && !CLASSES_TOO.contains(w) && KEYWORDS.contains(w.toLowerCase())) return " Java cares about capital letters: the word is " + w.toLowerCase() + ".";
        }
        Matcher m = Pattern.compile("(?:\\}\\s*)?([A-Za-z]\\w*+)\\s*[\\w\"({!].*").matcher(bare);  // at the beginning of the line, and no variable = ...
        boolean once = m.matches() && Pattern.compile("\\b" + m.group(1) + "\\b").matcher(source).results().count() < 2;  // what comes more than once is a name of the learner's
        if (once && !KEYWORDS.contains(m.group(1))) {
            for (String k : KEYWORDS) if (near(k, m.group(1))) return " Did you mean " + k + "?";
        }
        return "";
    }

    /**
     * For "cannot find symbol". symbol: "variable totl", "method println(int)" or "class Sting"; it: the variable in front of the
     * dot, or an empty text; type: the kind of what stands there, or the class around the line; at: the number of the line.
     */
    static String name(String file, int at, String symbol, String it, String type, String line) {
        Matcher m = Pattern.compile("(method|variable|class) (\\w+).*").matcher(symbol);
        if (!m.matches()) return "";
        boolean call = m.group(1).equals("method"), alone = it.isEmpty();
        String name = m.group(2), raw = type.replaceAll("<.*", "").replaceAll("^(Array|Linked)(?=List)|^(Linked)?(Hash|Tree)(?=Map|Set)", "");
        if (name.equals("console") || call && alone && name.matches("print(ln|f)?")) return " Java prints with System.out." + (name.equals("printf") ? "printf" : "println") + "( ).";
        if (call && alone && OF_MATH.contains(name)) return " " + name + " belongs to the class Math: write Math." + name + "( ).";
        if (call && alone && name.equals("len")) return " Java has no len. How long a text is, says length(), with a dot behind the text. An array has length without the brackets.";
        if (call && alone && name.equals("range")) return " Java has no range. A loop counts by itself: for (int i = 0; i < 3; i++).";
        if (call && alone && name.equals("sum")) return " Java has no sum for that. Go through the numbers with a loop, and add them up.";
        if (call && alone && name.equals("str")) return " String.valueOf( ) makes a text of a number.";
        if (symbol.startsWith("class ") && !CLASSES_TOO.contains(name) && KEYWORDS.contains(name.toLowerCase())) return " Java cares about capital letters: the word is " + name.toLowerCase() + ".";
        if (symbol.matches("class (integer|number|num)")) return " The type of a whole number is int.";
        if (symbol.equals("class str")) return " The type of a text is String.";
        String other = ALSO_CALLED.getOrDefault(raw + " " + name.toLowerCase(), "");
        if (call && !other.isEmpty()) return " Java calls it " + other + ".";
        if (type.endsWith("[]")) {
            return call ? " An array has no methods of its own, only length, without brackets. Go through it with a loop." : name.equalsIgnoreCase("length") ? " Java cares about capital letters: it is length." : near(name, "length") ? " Did you mean length?" : "";
        }
        String source = text(file), own = raw.isEmpty() ? "" : text(raw + ".java");
        if (call && alone && has(source, "\\[\\]\\s*" + name + "\\b")) return " " + name + " is an array and no method. The item at a position stands in square brackets: " + name + "[0].";
        if (symbol.startsWith("class ")) return ofClass(name);
        boolean value = m.group(1).equals("variable");
        boolean asClass = CLASSES.contains(name) || L.IMPORTS.containsKey(name) || !text(name + ".java").isEmpty();
        if (value && asClass && has(line, "\\b" + name + "\\s*\\.")) return "";  // Objects.hash(...): only its import is missing
        if (value && asClass) return " " + name + " is the name of a class. Here belongs a value, by the name of its variable.";
        if (value && alone && name.equalsIgnoreCase("pi")) return " Pi belongs to the class Math: write Math.PI.";
        if (value && alone && name.equalsIgnoreCase(raw) && has(line, "\\b" + name + "\\.")) return " Inside its own class, a field stands alone or with this. in front of it.";
        if (value && alone && has(line, "\\b" + name + "\\.")) {
            Set<String> classes = Set.of("System", "Math", "String", "Integer", "Double", "Character", "Files", "Arrays", "Collections", "Objects");  // asked by their name, without an object
            for (String c : classes) if (c.equalsIgnoreCase(name)) return " Java cares about capital letters: the class is called " + c + ".";
            for (String c : classes) if (near(c, name)) return " Did you mean " + c + "?";
        }
        if (value && raw.equals("System") && name.equals("error")) return " Java calls it System.err.";
        if (call && HOME.containsKey(name) && !raw.equals(HOME.get(name))) return " " + name + " belongs to the class " + HOME.get(name) + ": write " + HOME.get(name) + "." + name + "( ), with everything that it needs in the brackets.";
        if (call && alone && name.equals("open")) return " Java reads a whole text file with Files.readAllLines( ).";
        Class<?> known = own.isEmpty() ? known(raw) : null;
        if (known != null) {
            Set<String> methods = new TreeSet<>(), fields = new TreeSet<>();
            for (Method method : known.getMethods()) methods.add(method.getName());
            for (var field : known.getFields()) if (Modifier.isPublic(field.getModifiers())) fields.add(field.getName());
            if (!call && methods.contains(name)) return " " + name + " is a method: round brackets belong behind its name.";
            if (call && fields.contains(name)) return " " + name + " is a value and no method: leave the round brackets out.";
            String meant = pick(name, call ? methods : fields);
            return meant.isEmpty() && call && raw.matches("List|Set|Collection") ? " A list has no " + name + " of its own. Go through it with a loop, and take one item after the other." : meant;
        }
        if (own.isEmpty()) own = source;
        if (!call) {
            Set<String> names = alone ? around(source, at) : fields(own);
            names.removeIf(n -> CLASSES.contains(n) || L.IMPORTS.containsKey(n) || !text(n + ".java").isEmpty() || has(source, "\\b(class|record|enum|interface)\\s+" + n + "\\b"));
            String meant = pick(name, names);
            return !meant.isEmpty() ? meant : alone ? "" : unknownOf(name, raw, own);
        }
        Set<String> names = methods(own);
        for (String n : names) if (name.equalsIgnoreCase("get" + n)) return " It is called " + n + " there, without get.";
        for (String n : names) if (n.equalsIgnoreCase(name) && !n.equals(name)) return " The method is called " + n + ", and this line says " + name + ": Java cares about every capital letter.";
        String meant = pick(name, names);
        if (!meant.isEmpty()) return meant;
        Matcher given = Pattern.compile("method \\w+\\((\\w+)\\)").matcher(symbol);
        if (alone && given.matches() && methods(text(given.group(1) + ".java")).contains(name)) return " " + name + " belongs to " + L.article(given.group(1)) + ": the object stands in front of it, with a dot between them.";
        return alone ? "" : unknownOf(name, raw, own);
    }

    /** What to say when an object has nothing with that name. */
    static String unknownOf(String name, String type, String own) {
        if (has(own, "\\binterface\\s+" + type + "\\b")) return " All that Java knows of " + L.article(type) + " is what its interface promises, whatever kind it is. Ask it for that.";
        return has(own, "\\b(class|record|enum)\\s+" + type + "\\b") ? " " + type + ".java has nothing with that name. Look there for the names that it has." : "";
    }

    /** A type that Java does not know: one of its words, one of its classes, or one of the learner's, with a slip in it. */
    static String ofClass(String name) {
        Set<String> classes = new TreeSet<>(L.IMPORTS.keySet());
        classes.addAll(CLASSES);
        try {
            for (Path p : ownFiles()) classes.add(p.getFileName().toString().replace(".java", ""));
        } catch (IOException e) {
            // then without those
        }
        for (String k : KEYWORDS) if (near(k, name)) return " Did you mean " + k + "?";
        if (classes.contains(name + "Exception")) return " Its whole name is " + name + "Exception.";
        return pick(name, classes);
    }

    static final Pattern METHOD = Pattern.compile("[\\w>\\]]\\s+(\\w+)\\s*\\([^;{}()]*\\)\\s*(?:throws [\\w, ]+)?[;{]");

    /** The methods that a source declares or promises, and those that an enum and a record have by themselves. */
    static Set<String> methods(String source) {
        Set<String> names = new LinkedHashSet<>();
        Matcher m = METHOD.matcher(source);
        while (m.find()) if (!KEYWORDS.contains(m.group(1))) names.add(m.group(1));
        if (has(source, "\\benum\\s+\\w+")) names.addAll(List.of("valueOf", "values", "name", "ordinal"));
        Matcher record = Pattern.compile("\\brecord\\s+\\w+\\s*(?:<[^>]*>)?\\s*\\(([^)]*)\\)").matcher(source);
        if (record.find()) for (String part : record.group(1).split(",")) names.add(part.strip().replaceAll("^.*\\s", ""));
        return names;
    }

    static Set<String> fields(String source) {
        Set<String> names = new LinkedHashSet<>();
        Matcher m = Pattern.compile("(?m)^\\s*(?:(?:public|private|protected|static|final)\\s+)+[\\w<>\\[\\], ]+\\s(\\w+)\\s*(?:=[^;]*)?;").matcher(source);
        while (m.find()) names.add(m.group(1));
        return names;
    }

    /** The one of these names that was meant: the same with other capital letters, or with one typing slip. */
    static String pick(String name, Collection<String> names) {
        if (names.contains(name)) return "";
        for (String n : names) if (n.equalsIgnoreCase(name)) return " Java cares about capital letters: it is called " + n + ".";
        return names.stream().filter(n -> near(n, name)).max(Comparator.comparingInt(String::length)).map(n -> " Java does not know that name. Did you mean " + n + "?").orElse("");
    }

    /** A variable that the same method makes only further down, or an empty text. */
    static String below(String file, int at, String symbol) {
        if (!symbol.startsWith("variable ")) return "";
        String name = symbol.substring("variable ".length());
        List<String> lines = text(file).lines().toList();
        for (int i = at; i < lines.size() && !lines.get(i).matches("\\s*(public|private|protected|static)\\b.*\\(.*"); i++) {
            if (lines.get(i).matches("\\s*(final\\s+)?(?!return\\b|throw\\b|else\\b)\\w[\\w<>\\[\\], ]*\\s" + name + "\\s*(=[^=].*|;.*)")) return " " + name + " is made further down. A line knows only the names that are made above it.";
        }
        return "";
    }

    /** The names in the learner's method above the line, and the fields of the class. */
    static Set<String> around(String source, int at) {
        Set<String> near = new LinkedHashSet<>(), fields = new LinkedHashSet<>();
        List<String> lines = source.lines().toList();
        for (int i = 0; i < Math.min(at - 1, lines.size()); i++) {
            String line = lines.get(i);
            if (line.matches("\\s*(public|private|protected|static)\\b.*\\(.*")) near.clear();
            List<String> found = Arrays.stream(line.split("\\W+")).filter(w -> !w.isEmpty() && !KEYWORDS.contains(w)).toList();
            (line.matches("\\s*(public|private|protected|static|final)\\b[^(]*;\\s*") ? fields : near).addAll(found);
        }
        near.addAll(fields);
        return near;
    }

    static List<Path> ownFiles() throws IOException {
        if (L.folder == null) return List.of();
        try (var all = Files.list(L.folder)) {
            return all.filter(p -> p.toString().endsWith(".java")).sorted().toList();
        }
    }

    static Class<?> known(String type) {
        for (String home : List.of("java.lang.", "java.util.", "java.io.", "java.nio.file.", "java.util.stream.", "java.time.")) {
            try {
                return Class.forName(home + type, false, null);
            } catch (ClassNotFoundException | LinkageError e) {
                // then it lives somewhere else
            }
        }
        return null;
    }

    /** Does one typing slip lie between two names: a letter wrong, missing or too many, or two of them swapped? */
    static boolean near(String a, String b) {
        int shorter = Math.min(a.length(), b.length()), i = 0, j = 0;
        if (shorter < 3 || a.equals(b)) return false;
        while (i < shorter && a.charAt(i) == b.charAt(i)) i++;
        while (j < shorter - i && a.charAt(a.length() - 1 - j) == b.charAt(b.length() - 1 - j)) j++;
        String x = a.substring(i, a.length() - j), y = b.substring(i, b.length() - j);
        return x.length() <= 1 && y.length() <= 1 || x.length() == 2 && y.length() == 2 && x.charAt(0) == y.charAt(1) && x.charAt(1) == y.charAt(0);
    }

    /** For an answer that is not right: code that compiles and does something else than it looks like. body: the inside of the method. */
    static String legal(String body) {
        String code = body.replaceAll("'(\\\\.|[^'\\\\])'", "' '");
        Matcher m = Pattern.compile("\\b(\\w+)\\s*=\\s*\\1\\s*(\\+\\+|--)").matcher(code);
        if (m.find()) return " " + m.group(1) + " = " + m.group(1) + m.group(2) + " puts the old number back into " + m.group(1) + ": " + m.group(1) + m.group(2) + " alone is enough.";
        if (has(code, "[\\w\\])]\\s*=\\+\\s*[\\w(]")) return " =+ only puts the value in. To add it to what is there, write +=.";
        m = Pattern.compile("\\b(if|for|while)\\s*\\(").matcher(code);
        while (m.find()) {
            int i = m.end(), open = 1;
            while (i < code.length() && open > 0) {
                char c = code.charAt(i++);
                if (c == '(') open++;
                if (c == ')') open--;
            }
            boolean endOfDo = m.group(1).equals("while") && code.substring(0, m.start()).stripTrailing().endsWith("}");
            if (!endOfDo && code.substring(i).stripLeading().startsWith(";")) {
                return " Right behind the brackets of the " + m.group(1) + " stands a semicolon. It ends there, and the lines below no longer belong to it.";
            }
        }
        m = Pattern.compile("\\bcase\\b[^:;{}>]*:([^:]*?)(?=\\bcase\\b|\\bdefault\\b)").matcher(code);
        while (m.find()) {
            if (m.group(1).contains(";") && !has(m.group(1), "\\b(break|return|throw|continue|yield)\\b")) {
                return " In a switch with a colon behind each case, Java runs on into the next case. End every case with break, or write an arrow in place of the colon.";
            }
        }
        return "";
    }
}
