/** Chapter 3: percent and formatRupees in Numbers.java. */
public class CheckTypes {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("percent", CheckTypes::percent),
                L.task("format_rupees", CheckTypes::formatRupees));
    }

    static void percent() throws Exception {
        L.Fn percent = L.code("Numbers.java").method("percent", "public static double percent(int scored, int total)");
        double[][] cases = {{45, 60, 75}, {1, 3, 33.3}, {2, 3, 66.7}, {45, 50, 90}, {0, 50, 0}, {7, 0, 0}, {0, 0, 0}, {50, 50, 100}, {1, 1, 100}, {5, 8, 62.5}};
        for (double[] c : cases) {
            int scored = (int) c[0], total = (int) c[1];
            percent.gives(c[2], got -> {
                if (!(got instanceof Number n)) return "";
                double g = n.doubleValue(), exact = 100.0 * scored / total;
                if (total == 0) return " When total is 0 nothing can be divided: look at that case first, and give back 0.";
                if (g == 0) return " Dividing two ints throws the fraction away: make one side a double before you divide.";
                if (g != c[2] && (float) g == (float) c[2]) return " That number went through a float, which keeps only about 7 digits. Divide by 10.0, that is a double.";
                if (Math.abs(g - exact) < 1e-9) return " That is the exact value: it still has to be rounded to one decimal.";
                if (g == Math.floor(exact) || g == Math.rint(exact)) {
                    return " The decimal is gone. Is one int divided by another somewhere? One of the two has to be a double. And after Math.round, the last step divides by 10.0 and not by 10.";
                }
                if (Math.abs(g - exact / 100) < 0.051) return " That is the share, not the percentage: multiply by 100 before you round.";
                if (Math.abs(g - exact) < 0.005) return " Those are two decimals, and the task wants one: times 10 before Math.round, and divided by 10.0 after it.";
                if (g < exact && exact - g < 0.1) return " The rest was cut off there: (int) only cuts. Math.round goes to the nearest number, and that is up.";
                if (scored > 0 && Math.abs(g - 100.0 * total / scored) < 0.051) return " That is total divided by scored. The part stands in front of the /, and the whole behind it.";
                return "";
            }, scored, total);
        }
    }

    static void formatRupees() throws Exception {
        L.Fn formatRupees = L.code("Numbers.java").method("formatRupees", "public static String formatRupees(int paise)");
        int[] in = {1250, 5, 0, 120000, 99, 100, 123456789};
        String[] want = {"₹12.50", "₹0.05", "₹0.00", "₹1200.00", "₹0.99", "₹1.00", "₹1234567.89"};
        for (int i = 0; i < in.length; i++) {
            int paise = in[i];
            String right = want[i];
            formatRupees.gives(right, got -> {
                String g = String.valueOf(got);
                if (g.equals(right.replaceFirst("\\.0", "."))) return " The paise need two digits, always: %02d puts a 0 in front of a single one.";
                if (g.equals(right.replaceFirst("0$", ""))) return " The paise need two digits, always, also when the second one is a 0. %02d of a whole number shows two, and so does %.2f of a double.";
                if (g.equals(right.replaceFirst("\\.0", ". "))) return " %2d fills up with a space. %02d fills up with a 0.";
                if (paise > 0 && paise < 10 && g.equals("₹0." + paise + "0")) return " That says " + paise + "0 paise: the 0 belongs in front of the " + paise + ", not behind it.";
                if (paise % 100 > 0 && g.equals("₹" + paise / 100 + ".00")) return " The paise are lost: an int divided by an int keeps no fraction. Divide by 100.0, or take the paise with %.";
                if (!g.startsWith("₹") && Slips.has(L.raw("Numbers.java"), "'₹'")) return " Single quotes make a char, and in a sum with numbers a char is a number too, its place in a long table. Put ₹ into double quotes.";
                if (g.equals("₹" + paise / 100 + "." + paise)) return " Behind the dot stands only what is left over after the rupees: paise % 100.";
                if (paise == 1250 && g.equals("₹12.500000")) return " %f shows six decimals, and %.2f shows two.";
                if (g.contains("02d") || g.contains("d.")) return " A place in the pattern begins with a percent sign: %d.";
                if (g.equals(right.substring(1))) return " The rupee sign is missing.";
                if (g.endsWith(right.substring(1)) && !g.startsWith("₹")) return " In front stands the rupee sign, ₹. You can copy it from the lesson.";
                if (g.replace(" ", "").equals(right)) return " There is a space too many.";
                if (g.replace(",", "").equals(right)) return " No commas, please: the task wants only the sign, the rupees, a dot and the paise.";
                if (paise == 1250 && g.equals("₹50.12")) return " The two numbers stand the wrong way round.";
                if (paise == 1250 && g.equals("₹125.00")) return " One rupee is 100 paise.";
                if (g.replace(",", ".").equals(right)) return " Between the rupees and the paise stands a dot.";
                if (g.replace("\"", "").equals(right)) return " The quotes in the lesson only show that it is a text: they do not belong into the answer.";
                if (paise > 1_000_000 && g.startsWith("₹12345")) return " The last paisa of a big amount is wrong: a float keeps only about 7 digits, and (int) cuts a double down. Whole numbers with / and % are always exact.";
                return "";
            }, paise);
        }
    }
}
