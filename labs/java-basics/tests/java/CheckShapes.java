import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.Arrays;
import java.util.List;

/** Chapter 10: area() in Rect.java and Circle.java, and totalArea in Shapes.java. */
public class CheckShapes {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("areas", CheckShapes::areas),
                L.task("total_area", CheckShapes::totalArea));
    }

    static void areas() throws Exception {
        L.Code rect = L.code("Rect.java");
        for (double[] r : new double[][] {{3, 4, 12}, {2.5, 2, 5}}) {
            Object got = area(rect, "Rect", r[0], r[1]);
            if (!near(got, r[2])) {
                String more = near(got, 2 * (r[0] + r[1])) ? " That is the way around the rectangle. The area is width times height." : near(got, r[0] + r[1]) ? " That is the sum. The area is width times height." : "";
                throw L.no("new Rect(" + text(r[0]) + ", " + text(r[1]) + ").area() gave " + L.show(got) + ", but it should be " + r[2] + "." + more, r[2], got);
            }
        }
        L.Code circle = L.code("Circle.java");
        for (double radius : new double[] {3, 1, 2.5}) {
            double want = Math.PI * radius * radius;
            Object got = area(circle, "Circle", radius);
            if (!near(got, want)) {
                String more = near(got, 2 * Math.PI * radius) ? " That is the way around the circle (2 times pi times the radius). The area is pi times the radius squared, and squared means radius * radius."
                        : got instanceof Double d && Math.abs(d - want) < 0.02 * want ? " Nearly: Math.PI knows more digits of pi than 3.14." : "";
                throw L.no("new Circle(" + text(radius) + ").area() gave " + L.show(got) + ", but it should be about " + Math.round(want * 1000) / 1000.0 + "." + more, want, got);
            }
        }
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

    /** The shapes in these lists are the check's own, so totalArea is judged alone, whatever Rect and Circle say. */
    static void totalArea() throws Exception {
        L.Code code = L.code("Shapes.java");
        L.Fn totalArea = code.method("totalArea", "public static double totalArea(List<Shape> shapes)");
        Class<?> shape = code.type("Shape");
        if (!shape.isInterface()) throw L.no("Shape in Shape.java should stay an interface: that is what every shape promises to keep.");
        double[][] areas = {{12, Math.PI}, {}, {5}, {1.004, 1.004, 1.004}, {12, Math.PI, 4 * Math.PI, 0.28}};
        double[] want = {15.14, 0.0, 5.0, 3.01, 27.99};
        for (int i = 0; i < areas.length; i++) {
            double[] list = areas[i];
            totalArea.gives(want[i], got -> {
                double g = got instanceof Number n ? n.doubleValue() : 0;
                double sum = Arrays.stream(list).sum();
                double each = Arrays.stream(list).map(a -> Math.round(a * 100) / 100.0).sum();
                if (list.length > 1 && g == sum) return " Round the total to two decimals.";
                if (list.length > 1 && g == each) return " Add up the exact areas first, and round once, at the end.";
                if (list.length > 1 && Math.abs(g - list[list.length - 1]) < 0.01) return " That is only the last shape: add each area to the total.";
                if (list.length > 1 && Math.abs(g - list[0]) < 0.01) return " That is only the first shape: is there a return inside the loop?";
                return "";
            }, Arrays.stream(list).mapToObj(a -> make(shape, a)).toList());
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
