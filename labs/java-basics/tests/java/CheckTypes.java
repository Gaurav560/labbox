/** Chapter 3: percent and formatRupees in Numbers.java. */
public class CheckTypes {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("percent", CheckTypes::percent),
                L.task("format_rupees", CheckTypes::formatRupees));
    }

    static void percent() throws Exception {
        L.Fn percent = L.code("Numbers.java").method("percent", "public static double percent(int scored, int total)");
        double[][] cases = {{45, 60, 75}, {1, 3, 33.3}, {2, 3, 66.7}, {45, 50, 90}, {0, 50, 0}, {7, 0, 0}, {0, 0, 0}, {50, 50, 100}};
        for (double[] c : cases) {
            int scored = (int) c[0], total = (int) c[1];
            percent.gives(c[2], got -> {
                if (!(got instanceof Number n)) return "";
                double g = n.doubleValue(), exact = 100.0 * scored / total;
                if (total == 0) return " When total is 0 nothing can be divided: look at that case first, and give back 0.";
                if (g == 0) return " Dividing two ints throws the fraction away: make one side a double before you divide.";
                if (Math.abs(g - exact) < 1e-9) return " That is the exact value: it still has to be rounded to one decimal.";
                if (g == Math.floor(exact) || g == Math.rint(exact)) return " The decimal is gone: after Math.round, divide by 10.0 and not by 10.";
                if (Math.abs(g - exact / 100) < 0.051) return " That is the share, not the percentage: multiply by 100 before you round.";
                return "";
            }, scored, total);
        }
    }

    static void formatRupees() throws Exception {
        L.Fn formatRupees = L.code("Numbers.java").method("formatRupees", "public static String formatRupees(int paise)");
        int[] in = {1250, 5, 0, 120000, 99, 100};
        String[] want = {"₹12.50", "₹0.05", "₹0.00", "₹1200.00", "₹0.99", "₹1.00"};
        for (int i = 0; i < in.length; i++) {
            int paise = in[i];
            String right = want[i];
            formatRupees.gives(right, got -> {
                String g = String.valueOf(got);
                if (g.equals(right.replaceFirst("\\.0", "."))) return " The paise need two digits, always: %02d puts a 0 in front of a single one.";
                if (g.equals(right.substring(1))) return " The rupee sign is missing.";
                if (g.replace(" ", "").equals(right)) return " There is a space too many.";
                return "";
            }, paise);
        }
    }
}
