import java.io.IOException;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Pattern;

/** Chapter 10: the interface Shape, area() in Rect.java and Circle.java, and totalArea in Shapes.java. */
public class CheckShapes {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("areas", CheckShapes::areas),
                L.task("total_area", CheckShapes::totalArea));
    }

    static void areas() throws Exception {
        promise();
        L.Code rect = L.code("Rect.java");
        keepsIt(rect, "Rect");
        for (double[] r : new double[][] {{3, 4, 12}, {2.5, 2, 5}}) {
            Object got = area(rect, "Rect", r[0], r[1]);
            if (!near(got, r[2])) {
                String more = L.printed(r[2]) ? PRINTED
                        : near(got, 2 * (r[0] + r[1])) ? " That is the way around the rectangle. The area is width times height." : near(got, r[0] + r[1]) ? " That is the sum. The area is width times height."
                        : near(got, 0) ? " Its method area() still gives back 0." : near(got, Math.floor(r[0]) * Math.floor(r[1])) ? " The decimals are lost: a width can be 2.5, so do not make an int of it." : "";
                throw L.no("new Rect(" + text(r[0]) + ", " + text(r[1]) + ").area() gave " + L.show(got) + ", but it should be " + r[2] + "." + more, r[2], got);
            }
        }
        if (!declares("Circle")) {
            java.util.regex.Matcher other = Pattern.compile("\\b(?:class|record)\\s+(\\w+)").matcher(Slips.text("Circle.java"));
            if (!Files.isRegularFile(L.folder.resolve("Circle.java"))) throw L.no("there is no file Circle.java in the folder. A class lives in a file with its own name, and that name ends in .java.");
            if (other.find() && other.group(1).equalsIgnoreCase("Circle")) throw L.no("the class in Circle.java is called " + other.group(1) + ", and it should be Circle: Java cares about every capital letter.");
            throw L.no("Circle.java has no class Circle in it yet. Rect.java is a good model: a private field, a constructor that fills it, and the method area().");
        }
        L.Code circle = L.code("Circle.java");
        keepsIt(circle, "Circle");
        for (double radius : new double[] {3, 1, 2.5}) {
            double want = Math.PI * radius * radius;
            Object got = area(circle, "Circle", radius);
            if (!near(got, want)) {
                String more = L.printed(want) ? PRINTED : near(got, 2 * Math.PI * radius) ? " That is the way around the circle (2 times pi times the radius). The area is pi times the radius squared, and squared means radius * radius."
                        : near(got, 0) ? " Does the constructor put the radius into the field, and does area() use that field?"
                        : near(got, Math.PI * radius) ? " That is pi times the radius. The radius counts twice: radius * radius."
                        : near(got, Math.pow(Math.PI * radius, 2)) ? " There pi is squared too. Only the radius is."
                        : near(got, 3 * radius * radius) ? " There pi is 3: an int divided by an int keeps no fraction. Math.PI is ready for you."
                        : near(got, Math.round(want * 100) / 100.0) || near(got, Math.round(want * 10) / 10.0) || near(got, Math.rint(want)) ? " That is rounded. area() gives the exact number, and the rounding comes later, once, in totalArea."
                        : got instanceof Double d && Math.abs(d - want) < 0.02 * want ? " Nearly: Math.PI knows more digits of pi than 3.14." : "";
                throw L.no("new Circle(" + text(radius) + ").area() gave " + L.show(got) + ", but it should be about " + Math.round(want * 1000) / 1000.0 + "." + more, want, got);
            }
        }
        L.Fn area = circle.method("area", "public double area()");
        Object small = circle.make("Circle", 1.0), big = circle.make("Circle", 3.0);
        if (!near(area.on(small), Math.PI) || !near(area.on(big), 9 * Math.PI)) {
            throw L.no("one circle alone is right. But after new Circle(1) and new Circle(3), the first one says " + L.show(area.on(small)) + ". A static field belongs to the class, so all circles share one radius. Take the word static out: then every circle has its own.");
        }
    }

    static final String PRINTED = " Your code printed the right answer, but it did not give it back: whoever calls a method gets only what stands after return.";

    /** The interface Shape is there, and it promises a double area() that takes nothing. */
    static void promise() throws IOException {
        L.Code code = L.code("Shape.java");
        if (code.classes().isEmpty()) {
            throw L.no("Shape.java has no interface in it yet. Write the interface Shape with one promise: a method area() that takes nothing and gives back a double. In the worked example, Playable is such a promise.");
        }
        Class<?> shape = code.type("Shape");
        if (!shape.isInterface()) {
            throw L.no("Shape in Shape.java is a " + (shape.isRecord() ? "record" : shape.isEnum() ? "enum" : "class") + ". A promise that other classes keep is an interface: write the word interface in front of its name.");
        }
        List<Method> named = Arrays.stream(shape.getDeclaredMethods()).filter(m -> m.getName().equalsIgnoreCase("area")).toList();
        if (named.isEmpty()) throw L.no("the interface Shape does not promise an area() yet. It needs one line for it: what comes back (a double), the name area, empty brackets, and a semicolon.");
        Method area = named.stream().filter(m -> m.getName().equals("area") && m.getParameterCount() == 0).findFirst().orElse(named.get(0));
        if (!area.getName().equals("area")) throw L.no("the promise in Shape is called " + area.getName() + ", but it should be area: Java cares about every capital letter.");
        if (area.getParameterCount() > 0) throw L.no("area in the interface Shape wants something in its brackets. Every shape knows its own size, so the brackets stay empty: area().");
        if (area.getReturnType() != double.class) {
            throw L.no("area() in the interface Shape gives back " + (area.getReturnType() == void.class ? "nothing (void)" : "a value of type " + area.getReturnType().getSimpleName()) + ". It should give back a double, because an area can have decimals.");
        }
        if (!Modifier.isAbstract(area.getModifiers())) throw L.no("area() in the interface Shape has a body. A promise has none: after the brackets comes a semicolon, and each shape writes its own answer.");
    }

    /** The class signs the promise, so that Java treats its objects as shapes. */
    static void keepsIt(L.Code code, String type) {
        Class<?> c = code.type(type);
        if (!code.bytes.containsKey("Shape") || !code.type("Shape").isAssignableFrom(c)) {
            throw L.no(type + " does not promise to be a Shape yet. Write implements Shape behind its name, in front of the opening brace: then Java knows that every " + type + " is a Shape.");
        }
    }

    /** Can the three types of the first task be used at all? If not, that is why Shapes.java does not compile. */
    static boolean ready() throws IOException {
        try {
            promise();
            L.Code rect = L.code("Rect.java");
            keepsIt(rect, "Rect");
            rect.make("Rect", 3.0, 4.0);
            L.Code circle = L.code("Circle.java");
            keepsIt(circle, "Circle");
            circle.make("Circle", 3.0);
            return true;
        } catch (L.NotYet | L.Threw notReady) {
            return false;
        }
    }

    /** Is there a class, a record or an interface with this name in its own file? */
    static boolean declares(String type) throws IOException {
        Path file = L.folder.resolve(type + ".java");
        if (!Files.isRegularFile(file)) return false;
        String code = Files.readString(file).replaceAll("(?s)/\\*.*?\\*/", " ").replaceAll("//.*", " ");
        return Pattern.compile("\\b(?:class|record|interface|enum)\\s+" + type + "\\b").matcher(code).find();
    }

    static Object area(L.Code code, String type, Object... args) {
        return code.method("area", "public double area()").on(code.make(type, args));
    }

    static boolean near(Object got, double want) {
        return got instanceof Number n && Math.abs(n.doubleValue() - want) < 1e-9;
    }

    static String text(double d) {
        return d == Math.rint(d) ? String.valueOf((long) d) : String.valueOf(d);
    }

    /** Shapes.java, or what is missing in the task before it. */
    static L.Code shapes() throws IOException {
        try {
            return L.code("Shapes.java");
        } catch (L.NotYet e) {
            for (String type : List.of("Shape", "Rect", "Circle")) {
                if (!declares(type)) throw L.no("Shapes.java works with the types Shape, Rect and Circle, and there is no " + type + " in " + type + ".java yet. Finish the task before this one, and then come back.");
            }
            if (!ready()) throw L.no("Shapes.java works with your Shape, Rect and Circle, and they do not fit together yet. The message of the task before this one says what is missing. Finish that task, and then come back.");
            throw e;
        }
    }

    /** The shapes in these lists are the check's own, so totalArea is judged alone, whatever Rect and Circle say. */
    static void totalArea() throws Exception {
        L.Code code = shapes();
        L.Fn totalArea = code.method("totalArea", "public static double totalArea(List<Shape> shapes)");
        Class<?> shape = code.type("Shape");
        if (!shape.isInterface()) throw L.no("Shape in Shape.java should be an interface: that is what every shape promises to keep.");
        double[][] areas = {{12, Math.PI}, {}, {5}, {1.004, 1.004, 1.004}, {12, Math.PI, 4 * Math.PI, 0.28}};
        double[] want = {15.14, 0.0, 5.0, 3.01, 27.99};
        for (int i = 0; i < areas.length; i++) {
            double[] list = areas[i];
            double right = want[i];
            try {
                totalArea.gives(right, got -> {
                double g = got instanceof Number n ? n.doubleValue() : 0;
                double sum = Arrays.stream(list).sum();
                double each = Arrays.stream(list).map(a -> Math.round(a * 100) / 100.0).sum();
                if (g == 0 && sum > 0 && asksForTheKind()) return KINDS;
                if (list.length > 1 && g == sum) return " Round the total to two decimals.";
                if (list.length > 1 && g == each) return " Add up the exact areas first, and round once, at the end.";
                if (list.length > 1 && g == Math.floor(sum)) return " The decimals are gone. Is total a double? (An int drops everything after the point.) And do you divide by 100.0, not by 100?";
                if (list.length > 1 && Math.abs(g - list[list.length - 1]) < 0.01) return " That is only the last shape: add each area to the total.";
                if (list.length > 1 && Math.abs(g - list[0]) < 0.01) return " That is only the first shape: is there a return inside the loop?";
                if (list.length > 1 && g == Math.round(sum * 10) / 10.0) return " That is one decimal, and the task wants two: times 100 before Math.round, and divided by 100.0 after it.";
                if (g < right && right - g < 0.011) return " The rest was cut off there: (int) only cuts. Math.round goes to the nearest number, and that is up.";
                return "";
                }, Arrays.stream(list).mapToObj(a -> shape.isSealed() ? code.make("Rect", a, 1.0) : make(shape, a)).toList());
            } catch (L.Threw e) {
                if (!(e.getCause() instanceof ClassCastException)) throw e;
                L.OUT.print(L.trace(e.getCause()));
                throw L.no(e.call + " stopped with a ClassCastException" + L.learnerLine(e.getCause().getStackTrace()) + "." + KINDS);
            }
        }
    }

    static final String KINDS = " The shapes in this list are of kinds that your file has never heard of. Do not ask what kind a shape is: every Shape has an area(), so ask each of them for that.";

    /** Does totalArea look at the kind of a shape? */
    static boolean asksForTheKind() {
        try {
            return Pattern.compile("\\binstanceof\\b|\\bcase\\b|getClass|\\((Rect|Circle)\\)").matcher(L.body(L.source("Shapes.java"), "totalArea")).find();
        } catch (IOException e) {
            return false;
        }
    }

    static Object make(Class<?> shape, double area) {
        InvocationHandler answers = (self, method, args) -> switch (method.getName()) {
            case "area" -> area;
            case "toString" -> "a shape of " + area;
            case "hashCode" -> System.identityHashCode(self);
            case "equals" -> self == args[0];
            default -> throw new UnsupportedOperationException(method.getName());
        };
        return Proxy.newProxyInstance(shape.getClassLoader(), new Class<?>[] {shape}, answers);
    }
}
