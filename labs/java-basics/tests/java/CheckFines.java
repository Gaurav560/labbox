/** Chapter 6: two quiet bugs in Fines.java. */
public class CheckFines {
    public static void main(String[] args) throws Exception {
        L.run(args,
                L.task("fix_total_fines", CheckFines::totalFines),
                L.task("fix_can_borrow", CheckFines::canBorrow));
    }

    static void totalFines() throws Exception {
        L.Fn totalFines = L.code("Fines.java").method("totalFines", "public static int totalFines(int[] fines)");
        int[][] in = {{10, 20, 30}, {50}, {}, {5, 5}, {0, 0, 7}, {1, 2, 3, 4}};
        int[] want = {60, 50, 0, 10, 7, 10};
        for (int i = 0; i < in.length; i++) {
            int[] fines = in[i];
            int right = want[i];
            try {
                totalFines.gives(right, got -> got instanceof Number g ? why(fines, right, g.intValue()) : "", fines);
            } catch (L.Threw e) {
                String name = usedAsPosition();
                if (name.isEmpty() || !L.isA(e.getCause(), "ArrayIndexOutOfBoundsException")) throw e;
                L.OUT.print(L.trace(e.getCause()));
                throw L.no(e.call + " stopped with " + L.name(e.getCause()) + L.learnerLine(e.getCause().getStackTrace()) + ". In a for-each loop, " + name
                        + " is the fine itself and not its position: add " + name + ", without fines[ ] around it.");
            }
        }
    }

    static String why(int[] fines, int right, int got) {
        if (fines.length == 0) return " There are no fines, so there is nothing to pay.";
        if (fines.length == 1) return got == 0 ? " The only fine stands at position 0. Does the loop visit it?" : " There is only this one fine, so nothing else belongs in the total.";
        if (got == right - fines[0]) return " The first fine is missing from the total. Print i inside the loop: which positions does it visit?";
        if (got == right - fines[fines.length - 1] || got == fines[fines.length - 1]) {
            // 30 of 10, 20 and 30 can be both: the last one is missing, or only the last one is left
            boolean onlyLast = L.same(new int[] {totalOf(1, 2, 4)}, new int[] {4});
            return onlyLast ? " That is only the last fine: add each fine to the total instead of replacing it."
                    : " The last fine is missing from the total. Print i inside the loop: which positions does it visit?";
        }
        if (got == fines[0]) return " That is only the first fine: is there a return inside the loop?";
        if (got == fines.length * (fines.length - 1) / 2) return " Those are the positions, added up: 0 + 1 + 2. Add the fine that stands at each position.";
        return " Print i inside the loop: which positions does it visit?";
    }

    static int totalOf(int... fines) {
        try {
            return L.code("Fines.java").method("totalFines", "").call(fines) instanceof Number n ? n.intValue() : -1;
        } catch (Exception e) {
            return -1;
        }
    }

    /** The variable of a for-each loop over fines when it also stands inside fines[ ], or an empty text. */
    static String usedAsPosition() throws Exception {
        String body = L.body(L.source("Fines.java"), "totalFines");
        java.util.regex.Matcher loop = java.util.regex.Pattern.compile("for\\s*\\(\\s*\\w+\\s+(\\w+)\\s*:\\s*fines\\s*\\)").matcher(body);
        return loop.find() && body.matches("(?s).*fines\\s*\\[\\s*" + loop.group(1) + "\\s*\\].*") ? loop.group(1) : "";
    }

    static void canBorrow() throws Exception {
        L.Fn canBorrow = L.code("Fines.java").method("canBorrow", "public static boolean canBorrow(int borrowed, int limit)");
        int[][] in = {{4, 5}, {5, 5}, {6, 5}, {0, 1}, {0, 0}, {0, 5}};
        boolean[] want = {true, false, false, true, false, true};
        for (int i = 0; i < in.length; i++) {
            int borrowed = in[i][0];
            int limit = in[i][1];
            canBorrow.gives(want[i], got -> borrowed == limit ? " At the limit there is no room left. With " + borrowed + " of " + limit + " books, your comparison is still true, and it should be false."
                    : borrowed < limit ? " There is still room for " + (limit - borrowed) + "."
                    : " That is already over the limit.", borrowed, limit);
        }
    }
}
